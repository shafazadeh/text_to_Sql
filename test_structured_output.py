
from langchain_openai import ChatOpenAI

from src.config import settings
from src.llm_schemas import SQLGenerationOutput


llm = ChatOpenAI(
    model=settings.llm_model,
    api_key=settings.api_key.get_secret_value(),
    base_url=settings.llm_base_url,
    temperature=0,
    timeout=30,
    max_retries=0,
)


methods = [
    "json_schema",
    "function_calling",
    "json_mode",
]


prompt = """
Convert the question to a SQLite SELECT query.

Database schema:
products(id, name, price)

Question:
Show me product names and prices.

Return a JSON object containing:
- can_answer: boolean
- sql_query: string or null
- reason: string
"""


print("Model:", settings.llm_model)


for method in methods:

    print("\n" + "=" * 50)
    print("Method:", method)

    try:

        options = {
            "method": method,
            "include_raw": True,
        }

        if method != "json_mode":
            options["strict"] = True

        structured_llm = llm.with_structured_output(
            SQLGenerationOutput,
            **options
        )

        response = structured_llm.invoke(prompt)

        parsed = response.get("parsed")
        parsing_error = response.get("parsing_error")

        if parsing_error is not None:
            raise ValueError("Output parsing failed")

        if not isinstance(parsed, SQLGenerationOutput):
            raise ValueError("Unexpected output type")

        print(parsed.model_dump_json(indent=2))
        print("Result: PASSED")

    except Exception as exc:

        print("Result: FAILED")
        print("Error type:", type(exc).__name__)

        print(
            "HTTP status:",
            getattr(exc, "status_code", None)
        )
