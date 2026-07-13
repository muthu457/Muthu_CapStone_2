from __future__ import annotations

import json

from agents.llm_router import llm_router
from agents.state.state import AgentState


class VisualizationAgent:
    def run(self, state: AgentState) -> AgentState:
        fallback_metadata = {
            "primary_chart": {
                "type": "waterfall",
                "title": "Margin delta contribution by product",
                "x": "product",
                "y": "margin_delta",
                "dataset": "drivers",
            },
            "alternatives": [
                {"type": "bar", "dataset": "drivers", "x": "product", "y": "margin_delta"},
                {"type": "line", "dataset": "trend", "x": "month", "y": "margin"},
                {"type": "stacked_bar", "dataset": "drivers", "x": "product", "y": "margin_delta"},
                {"type": "table", "dataset": "drivers"},
            ],
            "kpi_cards": [
                {"label": "Margin Delta", "value": state.result_sets.get("primary", [{}])[0].get("margin_delta", 0)},
                {"label": "Top Negative Driver", "value": state.result_sets.get("drivers", [{}])[0].get("product", "N/A")},
            ],
        }

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a BI visualization assistant. Return JSON only with keys: "
                    "primary_chart, alternatives, kpi_cards. Keep chart choices simple and trustworthy."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Question: {state.question}\n"
                    f"Primary rows: {json.dumps(state.result_sets.get('primary', [])[:3])}\n"
                    f"Drivers rows: {json.dumps(state.result_sets.get('drivers', [])[:10])}\n"
                    f"Trend rows: {json.dumps(state.result_sets.get('trend', [])[:12])}\n"
                    f"Validation status: {state.validation_status}\n"
                    "Prefer contribution charts for drivers and line chart for trend."
                ),
            },
        ]

        result, record = llm_router.complete_json("viz_cheap", messages)
        state.llm_calls = [*state.llm_calls, record.model_dump()]
        state.cost_usd = round(state.cost_usd + record.cost_usd, 6)

        if result and isinstance(result, dict) and "primary_chart" in result:
            state.viz_metadata = result
        else:
            state.viz_metadata = fallback_metadata

        return state
