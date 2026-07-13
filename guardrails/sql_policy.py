from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

BLOCKED = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "MERGE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
}


@dataclass
class SQLPolicyResult:
    allowed: bool
    reason: str = ""


def check_sql_policy(sql: str, certified_tables: Iterable[str]) -> SQLPolicyResult:
    upper_sql = sql.upper()
    for op in BLOCKED:
        if re.search(rf"\\b{op}\\b", upper_sql):
            return SQLPolicyResult(False, f"Blocked SQL operation detected: {op}")

    if ";" in sql.strip().rstrip(";"):
        return SQLPolicyResult(False, "Multiple statements are not allowed")

    table_names = set(re.findall(r"(?:FROM|JOIN)\\s+([a-zA-Z0-9_\.]+)", sql, flags=re.IGNORECASE))
    for table_name in table_names:
        bare = table_name.split(".")[-1]
        if bare not in certified_tables:
            return SQLPolicyResult(False, f"Uncertified table used: {table_name}")

    return SQLPolicyResult(True, "SQL policy check passed")
