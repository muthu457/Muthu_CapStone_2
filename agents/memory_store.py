from __future__ import annotations

from typing import Any, Dict, List


class MemoryStore:
    def __init__(self) -> None:
        self.schema_memory: Dict[str, Any] = {}
        self.metric_definition_store: Dict[str, Any] = {}
        self.known_good_query_pairs: List[Dict[str, str]] = []
        self.previous_validated_examples: List[Dict[str, Any]] = []


memory_store = MemoryStore()
