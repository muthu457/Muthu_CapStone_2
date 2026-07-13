"""
LiteLLM-based routing layer for all agent LLM calls.

Model aliases resolve through env vars with provider fallback chains.
Every call records token usage and USD cost that accumulate in AgentState.
Degrades gracefully to empty string when no API key is present so the
deterministic fallback paths in each agent remain functional.
"""
from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, List, Optional, Type

import litellm
from pydantic import BaseModel

try:
    from langsmith import traceable
except Exception:
    # Fallback no-op decorator if LangSmith package is unavailable.
    def traceable(*args, **kwargs):
        def _decorator(fn):
            return fn
        return _decorator

# ── Suppress noisy litellm output in non-debug mode ───────────────────────────
litellm.drop_params = True
litellm.suppress_debug_info = True
try:
    litellm.ssl_verify = os.getenv("LITELLM_SSL_VERIFY", "true").lower() == "true"
except Exception:
    pass

# ── Request timeout (seconds) – keeps dev/demo runs snappy ───────────────────
_TIMEOUT: int = int(os.getenv("LLM_TIMEOUT_S", "20"))

# ── API key presence check ────────────────────────────────────────────────────
# When no recognised key is present the router skips the HTTP call entirely
# and returns an empty string, activating each agent's deterministic fallback.
_KNOWN_KEY_ENV_VARS = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "AZURE_API_KEY",
    "COHERE_API_KEY",
    "GEMINI_API_KEY",
    "XAI_API_KEY",
    "OPENROUTER_API_KEY"
)


def _any_key_configured() -> bool:
    if os.getenv("DISABLE_LLM", "false").lower() == "true":
        return False
    return any(os.getenv(k) for k in _KNOWN_KEY_ENV_VARS)


def _disabled_reason() -> str:
    if os.getenv("DISABLE_LLM", "false").lower() == "true":
        return "LLM disabled by config (DISABLE_LLM=true) – using agent fallback"
    return "No LLM API key configured – using agent fallback"

# ── Model alias → model string (all overridable via env vars) ─────────────────
# OpenRouter models: strong=Claude 3.5 Sonnet, fast=GPT-4o mini
_PRIMARY: Dict[str, str] = {
    "planner_strong":   os.getenv("LLM_PLANNER",           "openrouter/anthropic/claude-3.5-sonnet"),
    "validator_strong": os.getenv("LLM_VALIDATOR",         "openrouter/anthropic/claude-3.5-sonnet"),
    "sql_fast":         os.getenv("LLM_SQL",               "openrouter/openai/gpt-4o-mini"),
    "narrator_cheap":   os.getenv("LLM_NARRATOR",          "openrouter/openai/gpt-4o-mini"),
    "viz_cheap":        os.getenv("LLM_VIZ",               os.getenv("LLM_NARRATOR", "openrouter/openai/gpt-4o-mini")),
}

_FALLBACK: Dict[str, str] = {
    "planner_strong":   os.getenv("LLM_PLANNER_FALLBACK",   "openrouter/anthropic/claude-3-haiku"),
    "validator_strong": os.getenv("LLM_VALIDATOR_FALLBACK", "openrouter/anthropic/claude-3-haiku"),
    "sql_fast":         os.getenv("LLM_SQL_FALLBACK",       "openrouter/anthropic/claude-3-haiku"),
    "narrator_cheap":   os.getenv("LLM_NARRATOR_FALLBACK",  "openrouter/anthropic/claude-3-haiku"),
    "viz_cheap":        os.getenv("LLM_VIZ_FALLBACK",       os.getenv("LLM_NARRATOR_FALLBACK", "openrouter/anthropic/claude-3-haiku")),
}


class LLMCallRecord(BaseModel):
    agent: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    success: bool = True
    error: str = ""


class LiteLLMRouter:
    """Route agent LLM calls with fallback, retries, and per-call cost tracking."""

    def __init__(self, max_retries: int = 3) -> None:
        self.max_retries = max_retries

    # ── Low-level call ────────────────────────────────────────────────────────
    @traceable(run_type="llm", name="agent_litellm_completion")
    def _call(
        self,
        agent: str,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> Any:
        kwargs: Dict[str, Any] = {
            "model":       model,
            "messages":    messages,
            "temperature": temperature,
            "max_tokens":  max_tokens,
            "request_timeout": _TIMEOUT,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        return litellm.completion(**kwargs)

    # ── Public: raw string completion ─────────────────────────────────────────
    def complete(
        self,
        agent: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> tuple[str, LLMCallRecord]:
        primary  = _PRIMARY.get(agent, "openrouter/openai/gpt-4o-mini")
        fallback = _FALLBACK.get(agent, primary)
        models   = [primary] if primary == fallback else [primary, fallback]
        record   = LLMCallRecord(agent=agent, model=primary)
        start    = time.time()

        # Fast-fail when no API credentials are configured
        if not _any_key_configured():
            record.success = False
            record.error   = _disabled_reason()
            return "", record

        for attempt, model in enumerate(models):
            try:
                record.model = model
                resp = self._call(agent, model, messages, temperature, max_tokens, json_mode)
                content: str = resp.choices[0].message.content or ""

                if resp.usage:
                    record.prompt_tokens     = getattr(resp.usage, "prompt_tokens",     0)
                    record.completion_tokens = getattr(resp.usage, "completion_tokens", 0)
                try:
                    record.cost_usd = litellm.completion_cost(completion_response=resp)
                except Exception:
                    record.cost_usd = 0.0

                record.latency_ms = int((time.time() - start) * 1000)
                record.success    = True
                return content, record

            except Exception as exc:
                if attempt == len(models) - 1:
                    record.success    = False
                    record.error      = str(exc)[:256]
                    record.latency_ms = int((time.time() - start) * 1000)
                    return "", record
                time.sleep(2 ** attempt)  # exponential back-off before fallback

        return "", record  # unreachable; satisfies type checker

    # ── Public: JSON object completion ────────────────────────────────────────
    def complete_json(
        self,
        agent: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
    ) -> tuple[dict, LLMCallRecord]:
        content, record = self.complete(
            agent, messages, temperature=temperature, json_mode=True
        )
        if not content:
            return {}, record
        try:
            clean = content.strip()
            # Strip markdown code fences that some models add
            if clean.startswith("```"):
                lines = clean.split("\n")
                clean = "\n".join(lines[1:]).rsplit("```", 1)[0]
            return json.loads(clean), record
        except Exception:
            return {"raw_response": content}, record


# ── Module-level singleton ────────────────────────────────────────────────────
llm_router = LiteLLMRouter(max_retries=3)
