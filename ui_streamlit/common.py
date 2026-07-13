from __future__ import annotations

import json
import os
import requests
import streamlit as st


API_BASE = os.getenv("API_BASE", "http://localhost:8000")


def _candidate_api_bases() -> list[str]:
    """Return ordered API base candidates for local dev stability."""
    base = API_BASE.rstrip("/")
    candidates = [base]
    if "localhost" in base:
        candidates.append(base.replace("localhost", "127.0.0.1"))
    elif "127.0.0.1" in base:
        candidates.append(base.replace("127.0.0.1", "localhost"))
    # Keep order, remove duplicates
    return list(dict.fromkeys(candidates))


@st.cache_data(ttl=5, show_spinner=False)
def api_get(path: str):
    """Cached GET request with 5-second TTL for improved performance."""
    last_error: Exception | None = None
    for base in _candidate_api_bases():
        try:
            return requests.get(f"{base}{path}", timeout=30)
        except requests.exceptions.ConnectionError as ex:
            last_error = ex
            continue
    if last_error is not None:
        raise last_error
    return requests.get(f"{API_BASE}{path}", timeout=30)


def api_post(path: str, payload: dict):
    """Uncached POST request for form submissions."""
    last_error: Exception | None = None
    for base in _candidate_api_bases():
        try:
            return requests.post(f"{base}{path}", json=payload, timeout=60)
        except requests.exceptions.ConnectionError as ex:
            last_error = ex
            continue
    if last_error is not None:
        raise last_error
    return requests.post(f"{API_BASE}{path}", json=payload, timeout=60)


def api_get_ui(path: str, message: str = "Loading..."):
    with st.spinner(message):
        return api_get(path)


def api_post_ui(path: str, payload: dict, message: str = "Submitting..."):
    with st.spinner(message):
        return api_post(path, payload)


def require_question_id() -> str:
    qid = st.session_state.get("question_id", "")
    if not qid:
        st.warning("No question selected. Go to Ask Data page.")
        st.stop()
    return qid
