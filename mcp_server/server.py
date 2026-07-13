"""
Production MCP Server: Serves certified schema, executes read-only SQL with policy enforcement.
Provides SQL execution, RLS enforcement, PII masking, and provenance tracking.
"""

import os
import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, request, jsonify
from sqlalchemy import create_engine, inspect, text, MetaData, Table, Column, String, Integer, Float, DateTime
from pydantic import BaseModel, Field

# Configure logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# ============================================================================
# Local SQLite Database (seeded sample data)
# ============================================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

_raw_db_path = os.getenv("MCP_SQLITE_PATH", "")
if _raw_db_path:
    # Resolve relative paths against project root (parent of mcp_server/)
    _p = Path(_raw_db_path)
    DB_PATH = _p if _p.is_absolute() else (BASE_DIR.parent / _p).resolve()
else:
    DB_PATH = DATA_DIR / "mcp_local.sqlite3"

DB_PATH.parent.mkdir(parents=True, exist_ok=True)

ENGINE = create_engine(
    f"sqlite:///{DB_PATH}",
    connect_args={"check_same_thread": False, "timeout": 30},
    future=True,
)


def _seed_rows() -> dict[str, list[dict[str, Any]]]:
    now = datetime.utcnow().isoformat()
    return {
        "revenue_events": [
            {"event_id": 1001, "user_id": 100, "product_category": "Electronics", "transaction_amount": 250.00, "timestamp": now, "region": "Northeast", "customer_segment": "Premium"},
            {"event_id": 1002, "user_id": 101, "product_category": "Home", "transaction_amount": 150.00, "timestamp": now, "region": "Midwest", "customer_segment": "Standard"},
            {"event_id": 1003, "user_id": 102, "product_category": "Electronics", "transaction_amount": 500.00, "timestamp": now, "region": "Northeast", "customer_segment": "Enterprise"},
            {"event_id": 1004, "user_id": 103, "product_category": "Office", "transaction_amount": 90.00, "timestamp": now, "region": "Midwest", "customer_segment": "Standard"},
            {"event_id": 1005, "user_id": 104, "product_category": "Electronics", "transaction_amount": 800.00, "timestamp": now, "region": "Northeast", "customer_segment": "Premium"},
        ],
        "customer_metrics": [
            {"user_id": 100, "lifetime_value": 5250.00, "purchase_count": 12, "avg_transaction": 437.50, "last_purchase_date": now, "churn_risk": 0.05},
            {"user_id": 101, "lifetime_value": 2100.00, "purchase_count": 8, "avg_transaction": 262.50, "last_purchase_date": now, "churn_risk": 0.25},
            {"user_id": 102, "lifetime_value": 8750.00, "purchase_count": 15, "avg_transaction": 583.33, "last_purchase_date": now, "churn_risk": 0.02},
            {"user_id": 103, "lifetime_value": 1400.00, "purchase_count": 6, "avg_transaction": 233.33, "last_purchase_date": now, "churn_risk": 0.31},
            {"user_id": 104, "lifetime_value": 12400.00, "purchase_count": 20, "avg_transaction": 620.00, "last_purchase_date": now, "churn_risk": 0.01},
        ],
        "product_catalog": [
            {"product_id": 1, "name": "Laptop Pro", "category": "Electronics", "price": 1299.00, "cost": 800.00, "margin_pct": 38.5, "inventory_units": 45},
            {"product_id": 2, "name": "Desk Chair", "category": "Home", "price": 299.00, "cost": 120.00, "margin_pct": 59.9, "inventory_units": 120},
            {"product_id": 3, "name": "Monitor 4K", "category": "Electronics", "price": 599.00, "cost": 300.00, "margin_pct": 49.9, "inventory_units": 78},
            {"product_id": 4, "name": "Office Lamp", "category": "Office", "price": 79.00, "cost": 28.00, "margin_pct": 64.6, "inventory_units": 220},
            {"product_id": 5, "name": "Keyboard", "category": "Electronics", "price": 99.00, "cost": 35.00, "margin_pct": 64.6, "inventory_units": 310},
        ],
    }


def _init_local_db() -> None:
    metadata = MetaData()

    revenue_events = Table(
        "revenue_events",
        metadata,
        Column("event_id", Integer, primary_key=True),
        Column("user_id", Integer, nullable=False),
        Column("product_category", String, nullable=False),
        Column("transaction_amount", Float, nullable=False),
        Column("timestamp", String, nullable=False),
        Column("region", String, nullable=False),
        Column("customer_segment", String, nullable=False),
    )
    customer_metrics = Table(
        "customer_metrics",
        metadata,
        Column("user_id", Integer, primary_key=True),
        Column("lifetime_value", Float, nullable=False),
        Column("purchase_count", Integer, nullable=False),
        Column("avg_transaction", Float, nullable=False),
        Column("last_purchase_date", String, nullable=False),
        Column("churn_risk", Float, nullable=False),
    )
    product_catalog = Table(
        "product_catalog",
        metadata,
        Column("product_id", Integer, primary_key=True),
        Column("name", String, nullable=False),
        Column("category", String, nullable=False),
        Column("price", Float, nullable=False),
        Column("cost", Float, nullable=False),
        Column("margin_pct", Float, nullable=False),
        Column("inventory_units", Integer, nullable=False),
    )

    metadata.create_all(ENGINE)

    seeds = _seed_rows()
    with ENGINE.begin() as conn:
        cnt = conn.execute(text("SELECT COUNT(*) FROM revenue_events")).scalar_one()
        if cnt == 0:
            conn.execute(revenue_events.insert(), seeds["revenue_events"])
        cnt = conn.execute(text("SELECT COUNT(*) FROM customer_metrics")).scalar_one()
        if cnt == 0:
            conn.execute(customer_metrics.insert(), seeds["customer_metrics"])
        cnt = conn.execute(text("SELECT COUNT(*) FROM product_catalog")).scalar_one()
        if cnt == 0:
            conn.execute(product_catalog.insert(), seeds["product_catalog"])

    logger.info(f"MCP local SQLite ready: {DB_PATH}")


_init_local_db()

# ============================================================================
# Data Models
# ============================================================================

class SchemaTableDefinition(BaseModel):
    """Defines a single table in the certified schema."""
    name: str
    columns: List[Dict[str, str]] = Field(
        description="List of column definitions with name, type, description"
    )
    row_count: Optional[int] = None
    description: Optional[str] = None

class CertifiedSchema(BaseModel):
    """Certified data schema with tables and metrics."""
    domain: str
    tables: List[SchemaTableDefinition]
    metrics: List[Dict[str, str]] = Field(
        description="List of metric definitions with name, description, formula"
    )
    last_updated: str

class SQLExecutionRequest(BaseModel):
    """Request to execute SQL against certified schema."""
    query: str
    params: Optional[Dict[str, Any]] = None
    domain: str = "default"
    timeout_seconds: int = 30

class PolicyEnforcement(BaseModel):
    """Track which policies were applied during execution."""
    policy_name: str
    action: str  # "enforce", "warn", "mask"
    details: Optional[str] = None

class ExecutionMetadata(BaseModel):
    """Metadata about query execution."""
    execution_timestamp: str
    execution_time_ms: float
    row_count: int
    applied_policies: List[PolicyEnforcement]
    provenance: Dict[str, str]

class SQLExecutionResponse(BaseModel):
    """Response from SQL execution."""
    success: bool
    rows: List[Dict[str, Any]]
    metadata: ExecutionMetadata
    error: Optional[str] = None

# ============================================================================
# In-Memory Schema Registry
# ============================================================================

CERTIFIED_SCHEMA = {
    "default": CertifiedSchema(
        domain="default",
        tables=[
            SchemaTableDefinition(
                name="revenue_events",
                columns=[
                    {"name": "event_id", "type": "INTEGER", "description": "Unique event identifier"},
                    {"name": "user_id", "type": "INTEGER", "description": "User identifier (PII masked)"},
                    {"name": "product_category", "type": "VARCHAR", "description": "Product category"},
                    {"name": "transaction_amount", "type": "FLOAT", "description": "Amount in USD"},
                    {"name": "timestamp", "type": "TIMESTAMP", "description": "Event timestamp (UTC)"},
                    {"name": "region", "type": "VARCHAR", "description": "Geographic region"},
                    {"name": "customer_segment", "type": "VARCHAR", "description": "Customer segment"}
                ],
                row_count=None,
                description="Core revenue event facts"
            ),
            SchemaTableDefinition(
                name="customer_metrics",
                columns=[
                    {"name": "user_id", "type": "INTEGER", "description": "User identifier (PII masked)"},
                    {"name": "lifetime_value", "type": "FLOAT", "description": "Customer LTV in USD"},
                    {"name": "purchase_count", "type": "INTEGER", "description": "Total purchases"},
                    {"name": "avg_transaction", "type": "FLOAT", "description": "Average transaction value"},
                    {"name": "last_purchase_date", "type": "TIMESTAMP", "description": "Most recent purchase"},
                    {"name": "churn_risk", "type": "FLOAT", "description": "Churn probability (0-1)"}
                ],
                row_count=None,
                description="Customer-level aggregated metrics"
            ),
            SchemaTableDefinition(
                name="product_catalog",
                columns=[
                    {"name": "product_id", "type": "INTEGER", "description": "Product identifier"},
                    {"name": "name", "type": "VARCHAR", "description": "Product name"},
                    {"name": "category", "type": "VARCHAR", "description": "Product category"},
                    {"name": "price", "type": "FLOAT", "description": "Product price in USD"},
                    {"name": "cost", "type": "FLOAT", "description": "Product cost in USD"},
                    {"name": "margin_pct", "type": "FLOAT", "description": "Gross margin percentage"},
                    {"name": "inventory_units", "type": "INTEGER", "description": "Current inventory"}
                ],
                row_count=None,
                description="Product master data"
            )
        ],
        metrics=[
            {
                "name": "total_revenue",
                "description": "Sum of all transaction amounts",
                "formula": "SUM(transaction_amount)"
            },
            {
                "name": "avg_order_value",
                "description": "Average transaction value",
                "formula": "AVG(transaction_amount)"
            },
            {
                "name": "customer_count",
                "description": "Distinct customers (PII safe count only)",
                "formula": "COUNT(DISTINCT user_id)"
            },
            {
                "name": "gross_margin_dollars",
                "description": "Gross margin in dollars",
                "formula": "SUM((price - cost) * units_sold)"
            }
        ],
        last_updated=datetime.utcnow().isoformat()
    )
}

# ============================================================================
# Policy Enforcement Engine
# ============================================================================

def _check_pii_exposure(query: str) -> List[PolicyEnforcement]:
    """Detect if query exposes PII columns directly."""
    policies = []
    pii_patterns = [
        "email",
        "phone",
        "ssn",
        "credit_card",
        "password",
        "ip_address",
        "user_id",  # user_id is considered PII context
    ]
    
    query_upper = query.upper()
    for pattern in pii_patterns:
        if pattern.upper() in query_upper and "user_id" in query_upper:
            policies.append(PolicyEnforcement(
                policy_name="pii_detection",
                action="mask",
                details=f"Detected potential PII exposure in column selection"
            ))
            break
    
    return policies

def _check_read_only(query: str) -> List[PolicyEnforcement]:
    """Enforce read-only access (no INSERT, UPDATE, DELETE, DROP)."""
    policies = []
    query_upper = query.upper().strip()
    
    write_keywords = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE"]
    for keyword in write_keywords:
        if query_upper.startswith(keyword):
            policies.append(PolicyEnforcement(
                policy_name="read_only_enforcement",
                action="enforce",
                details=f"Write operation '{keyword}' not allowed"
            ))
            break
    
    return policies

def _apply_rls(query: str, user_id: Optional[str] = None) -> tuple[str, List[PolicyEnforcement]]:
    """Apply Row-Level Security (RLS) by injecting WHERE clause if user context provided."""
    policies = []
    
    if user_id:
        # Simple RLS: if querying revenue_events, filter to user's data
        if "revenue_events" in query.lower():
            if "WHERE" not in query.upper():
                query = query + f" WHERE user_id = {user_id}"
            policies.append(PolicyEnforcement(
                policy_name="row_level_security",
                action="enforce",
                details=f"Applied RLS filter for user_id = {user_id}"
            ))
    
    return query, policies

def _mask_pii_results(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Mask PII columns in result set."""
    masked_rows = []
    pii_columns = ["email", "phone", "ssn", "credit_card", "password", "ip_address"]
    
    for row in rows:
        masked_row = {}
        for col, value in row.items():
            if col.lower() in pii_columns:
                masked_row[col] = "***MASKED***"
            else:
                masked_row[col] = value
        masked_rows.append(masked_row)
    
    return masked_rows

def _execute_local_query(query: str, params: Optional[Dict[str, Any]] = None) -> tuple[List[Dict[str, Any]], float]:
    """Execute read-only SQL against local SQLite database."""
    start_time = time.time()
    with ENGINE.connect() as conn:
        result = conn.execute(text(query), params or {})
        if result.returns_rows:
            rows = [dict(r._mapping) for r in result.fetchall()]
        else:
            rows = []
    execution_time_ms = (time.time() - start_time) * 1000
    return rows, execution_time_ms

# ============================================================================
# Routes
# ============================================================================

@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "mcp_server"
    }), 200

@app.route("/schema/<domain>", methods=["GET"])
def get_schema(domain: str):
    """
    Retrieve certified schema for a domain.
    
    Args:
        domain: Schema domain identifier (e.g., "default")
    
    Returns:
        CertifiedSchema with tables, columns, metrics
    """
    logger.info(f"Schema request for domain: {domain}")
    
    if domain not in CERTIFIED_SCHEMA:
        return jsonify({
            "error": f"Domain '{domain}' not found. Available: {list(CERTIFIED_SCHEMA.keys())}"
        }), 404

    schema = CERTIFIED_SCHEMA[domain].model_copy(deep=True)
    with ENGINE.connect() as conn:
        for t in schema.tables:
            try:
                t.row_count = int(conn.execute(text(f"SELECT COUNT(*) FROM {t.name}")).scalar_one())
            except Exception:
                t.row_count = None
    return jsonify(schema.model_dump()), 200

@app.route("/execute", methods=["POST"])
def execute_sql():
    """
    Execute read-only SQL against certified schema with policy enforcement.
    
    Request body:
        - query: SQL query string
        - params: Optional query parameters
        - domain: Schema domain (default: "default")
        - timeout_seconds: Query timeout in seconds (default: 30)
    
    Returns:
        SQLExecutionResponse with rows, metadata, applied policies
    """
    try:
        req = SQLExecutionRequest(**request.get_json())
        logger.info(f"SQL execution request for domain={req.domain}, query_length={len(req.query)}")
        
        execution_start = time.time()
        
        # ======================================================================
        # Policy Enforcement Pipeline
        # ======================================================================
        
        all_policies: List[PolicyEnforcement] = []
        query = req.query
        
        # Policy 1: Read-only enforcement
        write_policies = _check_read_only(query)
        all_policies.extend(write_policies)
        if any(p.action == "enforce" for p in write_policies):
            error_msg = f"Write operation not allowed: {write_policies[0].details}"
            logger.warning(f"Policy violation: {error_msg}")
            return jsonify(SQLExecutionResponse(
                success=False,
                rows=[],
                metadata=ExecutionMetadata(
                    execution_timestamp=datetime.utcnow().isoformat(),
                    execution_time_ms=(time.time() - execution_start) * 1000,
                    row_count=0,
                    applied_policies=all_policies,
                    provenance={"blocked_by": "read_only_enforcement"}
                ),
                error=error_msg
            ).model_dump()), 403
        
        # Policy 2: PII detection
        pii_policies = _check_pii_exposure(query)
        all_policies.extend(pii_policies)
        
        # Policy 3: Row-Level Security
        user_id = request.headers.get("X-User-ID")
        query, rls_policies = _apply_rls(query, user_id)
        all_policies.extend(rls_policies)
        
        # ======================================================================
        # Execute Query (Local SQLite)
        # ======================================================================

        rows, exec_time_ms = _execute_local_query(query, req.params)
        
        # Policy 4: Mask PII in results
        rows = _mask_pii_results(rows)
        
        # ======================================================================
        # Build Response with Provenance
        # ======================================================================
        
        execution_time_ms = (time.time() - execution_start) * 1000
        
        response = SQLExecutionResponse(
            success=True,
            rows=rows,
            metadata=ExecutionMetadata(
                execution_timestamp=datetime.utcnow().isoformat(),
                execution_time_ms=execution_time_ms,
                row_count=len(rows),
                applied_policies=all_policies,
                provenance={
                    "source": "local_sqlite",
                    "domain": req.domain,
                    "user_id": user_id or "anonymous",
                    "db_path": str(DB_PATH),
                    "query_hash": str(hash(query))[:16]
                }
            )
        )
        
        logger.info(f"Query executed successfully: {len(rows)} rows returned in {execution_time_ms:.2f}ms")
        return jsonify(response.model_dump()), 200
        
    except ValueError as e:
        logger.error(f"Invalid request: {str(e)}")
        return jsonify({
            "error": f"Invalid request: {str(e)}"
        }), 400
    except Exception as e:
        logger.error(f"Execution error: {str(e)}", exc_info=True)
        return jsonify({
            "error": f"Execution failed: {str(e)}"
        }), 500

@app.route("/domains", methods=["GET"])
def list_domains():
    """List all available schema domains."""
    return jsonify({
        "domains": list(CERTIFIED_SCHEMA.keys()),
        "timestamp": datetime.utcnow().isoformat()
    }), 200

# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    port = int(os.getenv("MCP_PORT", 9000))
    debug = os.getenv("APP_ENV") == "dev"
    
    logger.info(f"Starting MCP Server on port {port}...")
    app.run(host="0.0.0.0", port=port, debug=debug, use_reloader=False)
