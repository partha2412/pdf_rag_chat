import re
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.config import settings
from app.services.auth import (
    clear_auth_cookie,
    get_user_for_token,
    login,
    revoke_token,
    set_auth_cookie,
    signup,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


def validate_email(email: str) -> None:
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Enter a valid email address.",
        )


async def current_user(
    token: Annotated[str | None, Cookie(alias=settings.AUTH_COOKIE_NAME)] = None,
) -> dict[str, str]:
    return await get_user_for_token(token)


async def optional_user(
    token: Annotated[str | None, Cookie(alias=settings.AUTH_COOKIE_NAME)] = None,
) -> dict[str, str] | None:
    if not token:
        return None
    return await get_user_for_token(token)


@router.post("/signup")
async def create_account(credentials: Credentials, response: Response):
    validate_email(credentials.email)
    authenticated_user, token = await signup(
        credentials.email, credentials.password
    )
    set_auth_cookie(response, token)
    return authenticated_user


@router.post("/login")
async def create_session(credentials: Credentials, response: Response):
    validate_email(credentials.email)
    user, token = await login(credentials.email, credentials.password)
    set_auth_cookie(response, token)
    return user


@router.get("/me")
async def get_current_user(user: dict[str, str] = Depends(current_user)):
    return user


@router.post("/logout")
async def end_session(
    response: Response,
    token: Annotated[str | None, Cookie(alias=settings.AUTH_COOKIE_NAME)] = None,
):
    await revoke_token(token)
    clear_auth_cookie(response)
    return {"status": "logged_out"}
