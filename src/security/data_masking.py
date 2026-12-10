
import json
import math

from sqlglot import parse_one, exp

from src.config import settings


PUBLIC_RESULT_FIELDS = {
    "name",
    "price",
    "category",
    "stock_quantity",
}


def is_analysis_allowed(sql: str) -> bool:

    try:
        statement = parse_one(sql, read="sqlite")

        if not isinstance(statement, exp.Select):
            return False

        # فقط SELECT ساده، ORDER BY و LIMIT
        allowed_args = {
            "expressions",
            "from",
            "from_",
            "order",
            "limit",
        }

        for key, value in statement.args.items():
            if value and key not in allowed_args:
                return False

        tables = list(statement.find_all(exp.Table))

        if len(tables) != 1:
            return False

        table = tables[0]

        if table.name.lower() != "products":
            return False

        if table.alias or table.db or table.catalog:
            return False

        # جلوگیری از Subquery
        if len(list(statement.find_all(exp.Select))) != 1:
            return False

        # فقط ستون‌های مستقیم و عمومی
        for expression in statement.expressions:

            if not isinstance(expression, exp.Column):
                return False

            if expression.name.lower() not in PUBLIC_RESULT_FIELDS:
                return False

        if not statement.expressions:
            return False

        # سایر ستون‌های استفاده‌شده، مثلاً در ORDER BY
        for column in statement.find_all(exp.Column):
            if column.name.lower() not in PUBLIC_RESULT_FIELDS:
                return False

        return True

    except Exception:
        return False


def sanitize_results(rows: list[dict]) -> list[dict]:

    if len(rows) > settings.max_analysis_rows:
        raise ValueError("Too many rows for LLM analysis")

    sanitized = []

    for row in rows:

        if not row:
            raise ValueError("Empty result row")

        for key, value in row.items():

            if key.lower() not in PUBLIC_RESULT_FIELDS:
                raise ValueError("Restricted result field")

            if value is not None and type(value) not in (
                str, int, float
            ):
                raise ValueError("Unsupported result value")

            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError("Invalid numeric value")

            if isinstance(value, str) and len(value) > 500:
                raise ValueError("Result value is too long")

        sanitized.append(dict(row))

    payload = json.dumps(
        sanitized,
        ensure_ascii=False
    )

    if len(payload) > settings.max_analysis_chars:
        raise ValueError("Analysis payload is too large")

    return sanitized
