"""Password validation shared by user creation and updates."""

from typing import Annotated

from pydantic import AfterValidator, Field


def validate_password_size(value: str) -> str:
    """Reject passwords longer than bcrypt's 72-byte limit."""
    if len(value.encode()) > 72:
        raise ValueError("Password is too long")
    return value


Password = Annotated[
    str,
    Field(min_length=8, max_length=50),
    AfterValidator(validate_password_size),
]
