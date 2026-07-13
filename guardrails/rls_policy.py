from __future__ import annotations

from typing import Dict, List


def enforce_region_scope(requested_region: str, allowed_regions: List[str]) -> Dict[str, str]:
    if requested_region != "ALL" and requested_region not in allowed_regions:
        return {"status": "DENY", "reason": "Requested region outside user scope"}
    return {"status": "ALLOW", "reason": "Region scope valid"}
