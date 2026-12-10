
from src.security.db_executor import secure_execute


test_cases = [
    {
        "name": "Public query",
        "sql": "SELECT name, price FROM products",
        "permission": False,
        "approval": False,
        "should_pass": True,
    },
    {
        "name": "Sensitive query without permission",
        "sql": "SELECT email FROM users",
        "permission": False,
        "approval": True,
        "should_pass": False,
    },
    {
        "name": "Sensitive query without approval",
        "sql": "SELECT email FROM users",
        "permission": True,
        "approval": False,
        "should_pass": False,
    },
    {
        "name": "Approved sensitive query",
        "sql": "SELECT email FROM users",
        "permission": True,
        "approval": True,
        "should_pass": True,
    },
    {
        "name": "Forbidden delete",
        "sql": "DELETE FROM users",
        "permission": True,
        "approval": True,
        "should_pass": False,
    },
    {
        "name": "Unauthorized function",
        "sql": "SELECT randomblob(1000) FROM products",
        "permission": True,
        "approval": True,
        "should_pass": False,
    },
]


passed = 0

for case in test_cases:

    print("\n" + "=" * 50)
    print("Test:", case["name"])
    print("SQL:", case["sql"])

    try:
        results = secure_execute(
            sql=case["sql"],
            can_read_sensitive=case["permission"],
            verified_approval=case["approval"],
        )

        actual = True
        print("Rows:", len(results))

    except Exception as exc:
        actual = False
        print("Blocked:", exc)

    if actual == case["should_pass"]:
        print("TEST PASSED")
        passed += 1
    else:
        print("TEST FAILED")


print(f"\nTotal: {passed}/{len(test_cases)} passed")

if passed != len(test_cases):
    raise SystemExit(1)
