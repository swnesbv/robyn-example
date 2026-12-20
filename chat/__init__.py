from __future__ import annotations

import json
from datetime import datetime

import jwt

from robyn import SubRouter, WebSocketDisconnect

from db_config.settings import settings
from db_config.storage_config import async_session

from account.opt_slc import visited, get_token_visited_payload
from options_select.opt_slc import templates, in_all, cookies

from chat.models import MessageChat


chat = SubRouter(prefix="/chat")

key = settings.SECRET_KEY
algorithm = settings.JWT_ALGORITHM


# Новый WS-API Robyn (старый класс WebSocket deprecated с 0.80).
# Префикс "/chat" применится к WS-маршруту при app.include_router(chat).
@chat.websocket("/item")
async def chat_ws(websocket):
    # идентичность берём из JWT, а не из клиентского сообщения (антиспуфинг)
    token = websocket.query_params.get("token")
    try:
        payload = jwt.decode(token or "", key, algorithms=[algorithm])
        owner = int(payload["user_id"])
        owner_email = str(payload["email"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        await websocket.close()
        return

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except (TypeError, ValueError):
                continue

            message = str(data.get("message", "")).strip()[:2000]
            if not message:
                continue

            async with async_session() as session:
                session.add(
                    MessageChat(
                        owner=owner,
                        owner_email=owner_email,
                        message=message,
                        created_at=datetime.now(),
                    )
                )
                await session.commit()

            # один broadcast вместо «send_to не тому + двойной json.dumps + broadcast»
            await websocket.broadcast(
                json.dumps(
                    {"message": message, "owner": owner, "owner_email": owner_email}
                )
            )
    except WebSocketDisconnect:
        pass


@chat_ws.on_connect
def on_connect(websocket):
    return json.dumps(
        {"message": "", "owner_email": datetime.now().strftime("%H:%M:%S")}
    )


@chat_ws.on_close
def on_close(websocket):
    return ""


@chat.get("/foo")
@visited()
async def get_foo(request):
    user = await get_token_visited_payload(request)
    async with async_session() as session:
        result = await in_all(session, MessageChat)

    context = {
        "request": request,
        "result": result,
        "user": user or {},
        "ws_token": cookies(request).get("visited", ""),
    }
    return templates.render_template("chat/chat.html", **context)
