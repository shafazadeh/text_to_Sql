from enum import Enum
from sqlglot import parse_one, exp


class RiskDecision(str, Enum):
    ALLOW = "allow"
    REVIEW = "review"
    DENY = "deny"


SENSITIVE_TABLES = {
    "users",
    "orders",
}

SENSITIVE_COLUMNS = {
    "email",
    "username",
    "user_id",
    "comment",
}


def classify_query(
    sql: str,
    can_read_sensitive: bool = False
) -> RiskDecision:

    statement = parse_one(sql, read="sqlite")

    tables = {
        table.name.lower()
        for table in statement.find_all(exp.Table)
    }

    columns = {
        column.name.lower()
        for column in statement.find_all(exp.Column)
    }

    is_sensitive = (
        bool(tables & SENSITIVE_TABLES)
        or bool(columns & SENSITIVE_COLUMNS)
        or statement.find(exp.Star) is not None
    )

    if is_sensitive:
        if not can_read_sensitive:
            return RiskDecision.DENY

        return RiskDecision.REVIEW

    return RiskDecision.ALLOW
