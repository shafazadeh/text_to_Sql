
import secrets

from dataclasses import dataclass

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)

from src.config import settings


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: str
    can_read_sensitive: bool
    can_approve: bool


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None
    = Depends(bearer_scheme),
) -> Principal:

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    token = credentials.credentials

    users = [
        (
            settings.viewer_token.get_secret_value(),
            Principal(
                "viewer-001",
                "viewer",
                False,
                False,
            )
        ),
        (
            settings.analyst_token.get_secret_value(),
            Principal(
                "analyst-001",
                "analyst",
                True,
                False,
            )
        ),
        (
            settings.approver_token.get_secret_value(),
            Principal(
                "approver-001",
                "approver",
                True,
                True,
            )
        ),
    ]

    for expected_token, principal in users:

        if secrets.compare_digest(
            token,
            expected_token
        ):
            return principal

    raise HTTPException(
        status_code=401,
        detail="Invalid credentials",
    )


def require_approver(
    user: Principal = Depends(get_current_user)
) -> Principal:

    if not user.can_approve:
        raise HTTPException(
            status_code=403,
            detail="Approver permission required",
        )

    return user
