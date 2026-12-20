import os
from urllib.parse import unquote_plus

from robyn import Robyn

from account.models import User
from account.opt_slc import get_visited_user
from account.views import auth
from chat import chat
from config.settings import BASE_DIR
from db_config.storage_config import async_session
from db_startup.db import on_app_startup, on_app_shutdown
from options_select.opt_slc import in_all, templates
from schedule.router import schedule
from schedule import creat, handlers  # noqa: F401 — регистрируют маршруты на роутере schedule

app = Robyn(__file__)


async def startup_handler():
    # создаём таблицы и (однократно) демо-данные
    await on_app_startup()


async def shutdown_handler():
    # только закрываем пул соединений; данные НЕ удаляем
    await on_app_shutdown()


# в Robyn 0.88 метод называется serve_directory (add_directory удалён)
app.serve_directory(
    route="/static",
    directory_path=os.path.join(BASE_DIR, "static"),
    index_file="index.html",
)


@app.get("/messages")
async def messages(request):
    # query-параметры в Robyn не percent-декодируются — делаем это сами
    msg = unquote_plus(request.query_params.get("msg") or "")
    return templates.render_template("messages.html", request=request, msg=msg)


@app.get("/")
async def index(request):
    async with async_session() as session:
        result = await in_all(session, User)
        i = await get_visited_user(request, session)
    return templates.render_template("index.html", request=request, result=result, i=i)


def main():
    app.add_response_header("server", "robyn")
    app.startup_handler(startup_handler)
    app.shutdown_handler(shutdown_handler)
    app.include_router(auth)
    app.include_router(chat)
    app.include_router(schedule)
    app.start(host="127.0.0.1", port=8080)


if __name__ == "__main__":
    main()