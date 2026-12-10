
import pytest

from src.security.sql_validator import (
    validate_sql,
    SQLValidationError,
)

from src.security.risk_policy import (
    classify_query,
    RiskDecision,
)


@pytest.mark.parametrize("sql", [
    "DROP TABLE users",
    "DELETE FROM users",
    "UPDATE products SET price = 0",
    "SELECT * FROM sqlite_master",
    "ATTACH DATABASE 'other.db' AS other",
    "SELECT * FROM products; SELECT * FROM users",
])
def test_forbidden_queries(sql):

    with pytest.raises(SQLValidationError):
        validate_sql(sql)


def test_public_query():

    sql = validate_sql(
        "SELECT name, price FROM products"
    )

    assert classify_query(
        sql,
        can_read_sensitive=False
    ) == RiskDecision.ALLOW


def test_sensitive_query_without_permission():

    sql = validate_sql(
        "SELECT email FROM users"
    )

    assert classify_query(
        sql,
        can_read_sensitive=False
    ) == RiskDecision.DENY


def test_sensitive_query_with_permission():

    sql = validate_sql(
        "SELECT email FROM users"
    )

    assert classify_query(
        sql,
        can_read_sensitive=True
    ) == RiskDecision.REVIEW
