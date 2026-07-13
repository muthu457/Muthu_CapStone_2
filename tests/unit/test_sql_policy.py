from guardrails.sql_policy import check_sql_policy


def test_blocks_mutation_sql() -> None:
    result = check_sql_policy("DELETE FROM cert_finance_margin_fact", ["cert_finance_margin_fact"])
    assert result.allowed is False


def test_allows_readonly_certified_sql() -> None:
    result = check_sql_policy("SELECT region FROM cert_finance_margin_fact", ["cert_finance_margin_fact"])
    assert result.allowed is True
