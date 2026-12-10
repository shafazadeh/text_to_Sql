
import pytest

from pydantic import ValidationError

from src.llm_schemas import SQLGenerationOutput


def test_valid_sql_output():

    result = SQLGenerationOutput(
        can_answer=True,
        sql_query="SELECT name FROM products",
        reason="Supported question",
    )

    assert result.can_answer is True
    assert result.sql_query is not None


def test_unsupported_question():

    result = SQLGenerationOutput(
        can_answer=False,
        sql_query=None,
        reason="Unsupported question",
    )

    assert result.can_answer is False
    assert result.sql_query is None


@pytest.mark.parametrize("data", [
    {
        "can_answer": True,
        "sql_query": None,
        "reason": "Invalid response",
    },
    {
        "can_answer": True,
        "sql_query": "",
        "reason": "Invalid response",
    },
    {
        "can_answer": False,
        "sql_query": "SELECT name FROM products",
        "reason": "Inconsistent response",
    },
    {
        "can_answer": "true",
        "sql_query": "SELECT name FROM products",
        "reason": "Invalid boolean",
    },
    {
        "can_answer": True,
        "sql_query": "SELECT name FROM products",
        "reason": "Supported question",
        "approval_status": "approved",
    },
])
def test_invalid_output(data):

    with pytest.raises(ValidationError):

        SQLGenerationOutput.model_validate(data)


from src.security.sql_validator import (
    validate_sql,
    SQLValidationError,
)


def test_structured_output_is_not_sql_validation():

    result = SQLGenerationOutput(
        can_answer=True,
        sql_query="DELETE FROM users",
        reason="Test forbidden operation",
    )

    with pytest.raises(SQLValidationError):

        validate_sql(result.sql_query)
