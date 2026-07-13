from __future__ import annotations

from typing import Any, Dict


CERTIFIED_SCHEMA = {
    "sales": {
        "tables": {
            "revenue_events": [
                "event_id",
                "user_id",
                "product_category",
                "transaction_amount",
                "timestamp",
                "region",
                "customer_segment",
            ],
            "customer_metrics": [
                "user_id",
                "lifetime_value",
                "purchase_count",
                "avg_transaction",
                "last_purchase_date",
                "churn_risk",
            ],
            "product_catalog": [
                "product_id",
                "name",
                "category",
                "price",
                "cost",
                "margin_pct",
                "inventory_units",
            ],
        },
        "freshness_ts": "2026-06-29T07:00:00Z",
        "certification": "gold",
    }
}

METRICS = {
    "margin": {
        "formula": "SUM(transaction_amount)",
        "grain": "region,product_category,time",
        "source_tables": ["revenue_events"],
        "description": "Revenue proxy based on transaction amount.",
    },
    "margin_pct": {
        "formula": "AVG(transaction_amount)",
        "grain": "region,time",
        "source_tables": ["revenue_events"],
        "description": "Average transaction value proxy.",
    },
}


def get_certified_schema(domain: str) -> Dict[str, Any]:
    if domain not in CERTIFIED_SCHEMA:
        raise ValueError(f"No certified schema available for domain '{domain}'")
    return CERTIFIED_SCHEMA[domain]


def get_metric_definition(metric_name: str) -> Dict[str, Any]:
    if metric_name not in METRICS:
        raise ValueError(f"Metric '{metric_name}' not found in semantic layer")
    return METRICS[metric_name]
