
from typing import Self

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator,
)


class SQLGenerationOutput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    can_answer: bool = Field(
        description=(
            "Whether the question can be answered "
            "using the provided database schema."
        )
    )

    sql_query: str | None = Field(
        description=(
            "Exactly one read-only SQLite SELECT query. "
            "Null if the question cannot be answered."
        )
    )

    reason: str = Field(
        description=(
            "A brief explanation of the decision."
        )
    )

    @model_validator(mode="after")
    def validate_consistency(self) -> Self:

        if self.can_answer:

            if not self.sql_query:
                raise ValueError(
                    "SQL query is required"
                )

            if not self.sql_query.strip():
                raise ValueError(
                    "SQL query cannot be empty"
                )

            if len(self.sql_query) > 5000:
                raise ValueError(
                    "SQL query is too long"
                )

        elif self.sql_query is not None:

            raise ValueError(
                "SQL must be null when can_answer is false"
            )

        return self
