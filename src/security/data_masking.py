PUBLIC_RESULT_FIELDS = {
    "name",
    "price",
    "category",
    "stock_quantity",
    "count",
}


def sanitize_results(rows: list[dict]) -> list[dict]:

    return [
        {
            key: value
            for key, value in row.items()
            if key.lower() in PUBLIC_RESULT_FIELDS
        }
        for row in rows
    ]
