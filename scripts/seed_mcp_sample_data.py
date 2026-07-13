from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

random.seed(20260701)

DB_PATH = Path("mcp_server/data/mcp_local.sqlite3")
N_CUSTOMERS = 1000
N_PRODUCTS = 1000
N_EVENTS = 1000

CATEGORIES = [
    "Electronics",
    "Furniture",
    "Office Supplies",
    "Software",
    "Accessories",
    "Appliances",
    "Services",
    "Apparel",
    "Health",
    "Industrial",
]

BASE_PRICE_BY_CATEGORY = {
    "Electronics": 520,
    "Furniture": 780,
    "Office Supplies": 120,
    "Software": 340,
    "Accessories": 70,
    "Appliances": 460,
    "Services": 300,
    "Apparel": 95,
    "Health": 160,
    "Industrial": 890,
}

BASE_MARGIN_BY_CATEGORY = {
    "Electronics": 0.24,
    "Furniture": 0.19,
    "Office Supplies": 0.28,
    "Software": 0.67,
    "Accessories": 0.36,
    "Appliances": 0.22,
    "Services": 0.71,
    "Apparel": 0.31,
    "Health": 0.34,
    "Industrial": 0.17,
}

REGIONS = ["Northeast", "Midwest", "South", "West"]
SEGMENTS = ["Enterprise", "SMB", "Consumer", "Public Sector"]
PROBLEM_CATEGORIES = {"Electronics", "Furniture", "Office Supplies"}

REGION_WEIGHTS = [0.27, 0.23, 0.27, 0.23]
SEGMENT_WEIGHTS = [0.28, 0.36, 0.26, 0.10]
NORMAL_CAT_WEIGHTS = [0.13, 0.11, 0.12, 0.10, 0.10, 0.09, 0.09, 0.10, 0.08, 0.08]
DROP_CAT_WEIGHTS = [0.20, 0.18, 0.20, 0.07, 0.07, 0.07, 0.07, 0.06, 0.04, 0.04]

BASE_TXN_BY_CATEGORY = {
    "Electronics": 460,
    "Furniture": 620,
    "Office Supplies": 90,
    "Software": 310,
    "Accessories": 60,
    "Appliances": 430,
    "Services": 280,
    "Apparel": 85,
    "Health": 140,
    "Industrial": 760,
}


def random_datetime(start_dt: datetime, end_dt: datetime) -> datetime:
    span = int((end_dt - start_dt).total_seconds())
    return start_dt + timedelta(seconds=random.randint(0, span))


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Reset existing data for deterministic ids and clean samples.
    cur.execute("DELETE FROM revenue_events")
    cur.execute("DELETE FROM product_catalog")
    cur.execute("DELETE FROM customer_metrics")

    # product_catalog
    product_rows = []
    for pid in range(1, N_PRODUCTS + 1):
        category = CATEGORIES[(pid - 1) % len(CATEGORIES)]
        base = BASE_PRICE_BY_CATEGORY[category]
        margin = BASE_MARGIN_BY_CATEGORY[category] + random.uniform(-0.05, 0.05)
        margin = min(max(margin, 0.08), 0.78)
        price = round(max(10, random.gauss(base, base * 0.23)), 2)
        cost = round(price * (1 - margin), 2)
        margin_pct = round(((price - cost) / price) * 100, 2)
        inventory_units = random.randint(20, 1800)
        name = f"{category} Product {pid:04d}"
        product_rows.append((pid, name, category, price, cost, margin_pct, inventory_units))

    cur.executemany(
        """
        INSERT INTO product_catalog (
            product_id, name, category, price, cost, margin_pct, inventory_units
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        product_rows,
    )

    # customer_metrics
    start_last_purchase = datetime(2025, 1, 1)
    end_last_purchase = datetime(2026, 6, 30)
    range_days = (end_last_purchase - start_last_purchase).days

    customer_rows = []
    for uid in range(1, N_CUSTOMERS + 1):
        purchase_count = random.randint(1, 48)
        avg_txn = round(random.uniform(25, 1200), 2)
        ltv = round(avg_txn * purchase_count * random.uniform(0.85, 1.45), 2)
        last_purchase_date = (
            start_last_purchase + timedelta(days=random.randint(0, range_days))
        ).strftime("%Y-%m-%d")
        churn_risk = round(min(max(random.betavariate(1.8, 4.6), 0.01), 0.99), 4)
        customer_rows.append(
            (uid, ltv, purchase_count, avg_txn, last_purchase_date, churn_risk)
        )

    cur.executemany(
        """
        INSERT INTO customer_metrics (
            user_id, lifetime_value, purchase_count, avg_transaction, last_purchase_date, churn_risk
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        customer_rows,
    )

    # revenue_events
    q1_start = datetime(2026, 1, 1)
    q1_end = datetime(2026, 3, 31)
    q2_start = datetime(2026, 4, 1)
    q2_end = datetime(2026, 6, 30)

    event_rows = []
    for eid in range(1, N_EVENTS + 1):
        in_q2 = eid > (N_EVENTS // 2)
        ts = random_datetime(q2_start, q2_end) if in_q2 else random_datetime(q1_start, q1_end)

        region = random.choices(REGIONS, weights=REGION_WEIGHTS, k=1)[0]
        if in_q2 and region == "Northeast":
            category = random.choices(CATEGORIES, weights=DROP_CAT_WEIGHTS, k=1)[0]
        else:
            category = random.choices(CATEGORIES, weights=NORMAL_CAT_WEIGHTS, k=1)[0]

        segment = random.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0]
        user_id = random.randint(1, N_CUSTOMERS)

        amount = random.gauss(
            BASE_TXN_BY_CATEGORY[category],
            max(12, BASE_TXN_BY_CATEGORY[category] * 0.18),
        )

        # Encode business story: Q2 Northeast softness, strongest in selected categories.
        if in_q2 and region == "Northeast":
            amount *= 0.83
            if category in PROBLEM_CATEGORIES:
                amount *= 0.82

        if segment == "Enterprise":
            amount *= 1.16
        elif segment == "Consumer":
            amount *= 0.86

        transaction_amount = round(max(8.0, amount), 2)

        event_rows.append(
            (
                eid,
                user_id,
                category,
                transaction_amount,
                ts.strftime("%Y-%m-%d %H:%M:%S"),
                region,
                segment,
            )
        )

    cur.executemany(
        """
        INSERT INTO revenue_events (
            event_id, user_id, product_category, transaction_amount, timestamp, region, customer_segment
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        event_rows,
    )

    conn.commit()

    for table in ("customer_metrics", "product_catalog", "revenue_events"):
        row_count = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {row_count} rows")

    q1_ne = cur.execute(
        """
        SELECT AVG(transaction_amount)
        FROM revenue_events
        WHERE region='Northeast' AND timestamp >= '2026-01-01' AND timestamp < '2026-04-01'
        """
    ).fetchone()[0]

    q2_ne = cur.execute(
        """
        SELECT AVG(transaction_amount)
        FROM revenue_events
        WHERE region='Northeast' AND timestamp >= '2026-04-01' AND timestamp < '2026-07-01'
        """
    ).fetchone()[0]

    print(f"Northeast avg amount Q1: {q1_ne:.2f}")
    print(f"Northeast avg amount Q2: {q2_ne:.2f}")

    print("Top Q2 Northeast categories by event count:")
    for row in cur.execute(
        """
        SELECT product_category, COUNT(*) AS cnt, ROUND(AVG(transaction_amount), 2) AS avg_amt
        FROM revenue_events
        WHERE region='Northeast' AND timestamp >= '2026-04-01' AND timestamp < '2026-07-01'
        GROUP BY product_category
        ORDER BY cnt DESC, avg_amt ASC
        LIMIT 5
        """
    ):
        print(row)

    conn.close()
    print(f"\nSample data generation completed for: {DB_PATH}")


if __name__ == "__main__":
    main()
