from src.security.sql_validator import validate_sql
from src.security.risk_policy import classify_query


queries = [
    "SELECT name, price FROM products",
    "SELECT username, email FROM users",
    "DELETE FROM users WHERE id = 1",
    "DROP TABLE products",
    "SELECT * FROM sqlite_master",
]


for sql in queries:
    print("\n" + "=" * 50)
    print("SQL:", sql)

    try:
        validated_sql = validate_sql(sql)

        print("Validation: PASSED")

        decision = classify_query(
            validated_sql,
            can_read_sensitive=True
        )

        print("Risk:", decision.value)

    except Exception as exc:
        print("Validation: BLOCKED")
        print("Reason:", str(exc))
