from __future__ import annotations

import urllib.parse
from http import cookies as http_cookies

from sqlalchemy import func, select

from robyn import Request, Response
from robyn.templating import JinjaTemplate

from config.settings import BASE_DIR

templates = JinjaTemplate(BASE_DIR / "templates")


def cookie_parser(cookie_string: str) -> dict[str, str]:
    obj = http_cookies.SimpleCookie()
    obj.load(cookie_string)
    return {key: morsel.value for key, morsel in obj.items()}


def cookies(request: Request) -> dict[str, str]:
    header = request.headers.get("cookie")
    return cookie_parser(header) if header else {}


def body_str(request: Request) -> str:
    body = request.body
    if isinstance(body, bytes):
        return body.decode("utf-8", "replace")
    return body or ""


def form_data(request: Request) -> dict[str, str]:
    """application/x-www-form-urlencoded -> dict (последнее значение ключа)."""
    return dict(urllib.parse.parse_qsl(body_str(request), keep_blank_values=True))


def form_lists(request: Request) -> dict[str, list[str]]:
    """То же, но со списками значений (чекбоксы del_img и т.п.)."""
    return urllib.parse.parse_qs(body_str(request), keep_blank_values=True)


def text_response(status_code: int, text: str) -> Response:
    return Response(
        status_code=status_code,
        headers={"content-type": "text/plain; charset=utf-8"},
        description=text,
    )


def redirect(location: str, status_code: int = 302) -> Response:
    return Response(
        status_code=status_code, headers={"location": location}, description=""
    )


def messages_redirect(msg: str) -> Response:
    return redirect("/messages?msg=" + urllib.parse.quote(msg))


async def all_total(session, model) -> int:
    stmt = await session.execute(select(func.count(model.id)))
    return stmt.scalar_one()


async def in_all(session, model):
    stmt = await session.execute(select(model))
    return stmt.scalars().all()


async def left_right_first(session, model, left, right):
    stmt = await session.execute(select(model).where(left == right))
    return stmt.scalars().first()


async def left_right_all(session, model, left, right):
    stmt = await session.execute(select(model).where(left == right))
    return stmt.scalars().all()


async def id_and_owner(session, model, obj, id):
    stmt = await session.execute(
        select(model).where(model.id == id, model.owner == obj)
    )
    return stmt.scalars().first()


async def owner_request(session, model, obj):
    stmt = await session.execute(select(model).where(model.owner == obj))
    return stmt.scalars().all()
