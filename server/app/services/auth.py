import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, Response, status
from pymongo.errors import DuplicateKeyError
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.services.chat_db import db

users = db["users"]
sessions = db["auth_sessions"]
chat_sessions = db["chat_sessions"]

PASSWORD_ITERATIONS = 310_000
SESSION_DURATION = timedelta(days=7)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"{PASSWORD_ITERATIONS}${salt.hex()}${password_hash.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        iterations, salt_hex, hash_hex = stored_hash.split("$")
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(password_hash.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def _public_user(user: dict[str, Any]) -> dict[str, str]:
    return {"id": str(user["_id"]), "email": user["email"]}


async def ensure_auth_indexes() -> None:
    await users.create_index("email", unique=True)
    await sessions.create_index("expires_at", expireAfterSeconds=0)
    await chat_sessions.create_index("session_id", unique=True)
    await chat_sessions.create_index([("user_id", 1), ("updated_at", -1)])


async def _create_session(user: dict[str, Any]) -> tuple[dict[str, str], str]:
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + SESSION_DURATION
    await sessions.insert_one(
        {"_id": token_hash, "user_id": user["_id"], "expires_at": expires_at}
    )
    return _public_user(user), token


async def signup(email: str, password: str) -> tuple[dict[str, str], str]:
    user: dict[str, Any] = {
        "email": normalize_email(email),
        "password_hash": await run_in_threadpool(hash_password, password),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        await users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None

    return await _create_session(user)


async def login(email: str, password: str) -> tuple[dict[str, str], str]:
    user = await users.find_one({"email": normalize_email(email)})
    password_is_valid = False

    if user:
        password_is_valid = await run_in_threadpool(
            verify_password, password, user["password_hash"]
        )

    if not user or not password_is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
        )

    return await _create_session(user)


async def get_user_for_token(token: str | None) -> dict[str, str]:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    session = await sessions.find_one(
        {"_id": token_hash, "expires_at": {"$gt": datetime.now(timezone.utc)}}
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    user = await users.find_one({"_id": session["user_id"]})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return _public_user(user)


async def revoke_token(token: str | None) -> None:
    if token:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        await sessions.delete_one({"_id": token_hash})


def set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def clear_auth_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.AUTH_COOKIE_NAME,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
