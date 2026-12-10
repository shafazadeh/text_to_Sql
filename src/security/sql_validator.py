from sqlglot import parse, exp
from sqlglot.errors import SqlglotError


class SQLValidationError(Exception):
    pass


ALLOWED_TABLES = {
    "users",
    "products",
    "orders",
    "reviews",
}

FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
)


def validate_sql(sql: str) -> str:
    if not sql or len(sql) > 5000:
        raise SQLValidationError("Invalid SQL length")

    try:
        statements = parse(sql, read="sqlite")
    except SqlglotError as exc:
        raise SQLValidationError("Invalid SQL syntax") from exc

    if len(statements) != 1:
        raise SQLValidationError(
            "Only one SQL statement is allowed"
        )

    statement = statements[0]

    if not isinstance(statement, exp.Select):
        raise SQLValidationError(
            "Only SELECT queries are allowed"
        )

    for node in statement.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            raise SQLValidationError(
                "Forbidden SQL operation"
            )

    # در نسخه آموزشی فعلاً CTE را پشتیبانی نمی‌کنیم.
    if statement.find(exp.CTE):
        raise SQLValidationError("CTE is not supported")

    tables = set()

    for table in statement.find_all(exp.Table):
        if table.db or table.catalog:
            raise SQLValidationError(
                "Qualified tables are not allowed"
            )

        if not isinstance(table.this, exp.Identifier):
            raise SQLValidationError(
                "Unsupported table expression"
            )

        tables.add(table.name.lower())

    if not tables or not tables.issubset(ALLOWED_TABLES):
        raise SQLValidationError(
            "Unauthorized table access"
        )

    return statement.sql(dialect="sqlite")
