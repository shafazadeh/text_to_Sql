
import sqlite3
import time

from pathlib import Path
from contextlib import closing

from src.config import settings
from src.security.sql_validator import validate_sql
from src.security.risk_policy import (
    classify_query,
    RiskDecision,
)


ALLOWED_TABLES = {
    "products",
    "users",
    "orders",
    "reviews",
}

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

ALLOWED_FUNCTIONS = {
    "count",
    "sum",
    "avg",
    "min",
    "max",
    "round",
    "coalesce",
    "lower",
    "upper",
    "length",
    "like",
}


def create_readonly_connection(db_path: str | Path):
    path = Path(db_path).resolve(strict=True)
    uri = f"{path.as_uri()}?mode=ro"

    conn = sqlite3.connect(
        uri,
        uri=True,
        timeout=2
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA query_only = ON")
    conn.execute("PRAGMA trusted_schema = OFF")

    return conn


def create_authorizer(allow_sensitive: bool = False):

    def authorize(action, arg1, arg2, db_name, source):

        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_READ:
            table = (arg1 or "").lower()
            column = (arg2 or "").lower()

            if db_name != "main":
                return sqlite3.SQLITE_DENY

            if table not in ALLOWED_TABLES:
                return sqlite3.SQLITE_DENY

            if not allow_sensitive:

                if table in SENSITIVE_TABLES:
                    return sqlite3.SQLITE_DENY

                if column in SENSITIVE_COLUMNS:
                    return sqlite3.SQLITE_DENY

            return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_FUNCTION:
            function_name = (arg2 or "").lower()

            if function_name in ALLOWED_FUNCTIONS:
                return sqlite3.SQLITE_OK

        return sqlite3.SQLITE_DENY

    return authorize


def secure_execute(
    sql: str,
    can_read_sensitive: bool = False,
    verified_approval: bool = False,
    db_path: str | Path | None = None,
) -> list[dict]:

    sql = validate_sql(sql)

    decision = classify_query(
        sql,
        can_read_sensitive
    )

    if decision == RiskDecision.DENY:
        raise PermissionError("Query denied")

    if decision == RiskDecision.REVIEW:
        if not verified_approval:
            raise PermissionError("Approval required")

    allow_sensitive = (
        can_read_sensitive
        and verified_approval
        and decision == RiskDecision.REVIEW
    )

    path = db_path or settings.db_path

    with closing(
        create_readonly_connection(path)
    ) as conn:

        conn.set_authorizer(
            create_authorizer(allow_sensitive)
        )

        deadline = (
            time.monotonic()
            + settings.query_timeout_seconds
        )

        conn.set_progress_handler(
            lambda: int(time.monotonic() > deadline),
            1000
        )

        cursor = conn.execute(sql)

        rows = cursor.fetchmany(
            settings.max_query_rows + 1
        )

        if len(rows) > settings.max_query_rows:
            raise ValueError(
                "Query result limit exceeded"
            )

        return [dict(row) for row in rows]
