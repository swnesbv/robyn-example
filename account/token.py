from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt

from robyn import Request, Response

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import left_right_first, text_response, messages_redirect

from .models import User


key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


def _decode_token(token: str | None, scope: str) -> str | None:
    if not token:
        return None
    try:
        payload = jwt.decode(token, key, algorithms=[algorithm])
    except jwt.PyJWTError:  # покрывает ExpiredSignature/InvalidToken/DecodeError
        return None
    if payload.get("scope") != scope:
        return None
    return payload.get("email")


async def verify_decode(request: Request) -> str | None:
    # request.queries удалён в Robyn 0.88 — только query_params
    return _decode_token(request.query_params.get("token"), "email_verification")


async def decode_reset_password(request: Request) -> str | None:
    return _decode_token(request.query_params.get("token"), "reset_password")


def _encode(email: str, scope: str, minutes: int) -> str:
    now = datetime.now(timezone.utc)  # utcnow() deprecated и naive
    payload = {
        "email": email,
        "exp": now + timedelta(minutes=minutes),
        "iat": now,
        "scope": scope,
    }
    return jwt.encode(payload, key, algorithm=algorithm)


def encode_email_verification(email: str) -> str:
    # единая точка: scope теперь есть и при регистрации, и при resend
    return _encode(email, "email_verification", settings.EMAIL_TOKEN_EXPIRY_MINUTES)


async def encode_reset_password(email: str) -> str:
    return _encode(email, "reset_password", settings.EMAIL_TOKEN_EXPIRY_MINUTES)


def encode_visited_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user.id,
        "name": user.name,
        "email": user.email,
        "iat": now,
        "exp": now + timedelta(seconds=settings.AUTH_COOKIE_MAX_AGE),  # раньше токена без срока
    }
    return jwt.encode(payload, key, algorithm=algorithm)


async def mail_verify(request: Request) -> Response:
    email = await verify_decode(request)
    if not email:
        return text_response(400, "Ссылка недействительна или устарела. Запросите подтверждение повторно.")

    async with async_session() as session:
        user = await left_right_first(session, User, User.email, email)
        if not user:
            return text_response(400, "Недействительный пользователь..! Пожалуйста, создайте учетную запись")
        if user.email_verified:
            return text_response(400, "Электронная почта пользователя уже подтверждена!")

        user.email_verified = True
        user.is_active = True
        await session.commit()

    return messages_redirect("Ok..!")