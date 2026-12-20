from __future__ import annotations

import functools

import jwt

from robyn import Request

from db_config.settings import settings
from db_config.storage_config import async_session
from options_select.opt_slc import cookies, left_right_first, redirect

from .models import User


key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


async def get_token_visited_payload(request: Request) -> dict | None:
    token = cookies(request).get("visited")
    if not token:
        return None
    try:
        # algorithms — СПИСОК; просроченный/битый токен не должен ронять страницу
        return jwt.decode(token, key, algorithms=[algorithm])
    except jwt.PyJWTError:
        return None


async def get_id_token_visited(request: Request) -> int | None:
    payload = await get_token_visited_payload(request)
    if payload and "user_id" in payload:
        return int(payload["user_id"])
    return None


async def get_token_visited(request: Request) -> str | None:
    payload = await get_token_visited_payload(request)
    return payload.get("email") if payload else None


async def get_visited(request, session):
    email = await get_token_visited(request)
    if not email:
        return None
    return await left_right_first(session, User, User.email, email)


async def get_visited_user(request, session):
    return await get_visited(request, session)


def visited():
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(request, *a, **ka):
            async with async_session() as session:
                user = await get_visited_user(request, session)
            if user:
                return await func(request, *a, **ka)
            return redirect("/auth/login")

        return wrapper

    return decorator
