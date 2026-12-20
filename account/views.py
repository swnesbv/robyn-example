from __future__ import annotations

import asyncio
import io
from datetime import datetime
from pathlib import Path, PurePosixPath

from PIL import Image

from robyn import SubRouter

from account import img
from account.models import User
from account.opt_slc import visited, get_token_visited_payload
from account.security import hash_password, verify_password
from account.token import (
    mail_verify,
    encode_reset_password,
    decode_reset_password,
    encode_email_verification,
    encode_visited_token,
)
from config.settings import BASE_DIR
from db_config.settings import settings
from db_config.storage_config import async_session
from mail.verify import verify_mail
from options_select.opt_slc import (
    templates,
    in_all,
    left_right_first,
    form_data,
    form_lists,
    redirect,
    messages_redirect,
    text_response,
)


auth = SubRouter(prefix="/auth")  # SubRouter(__name__, ...) deprecated в 0.87+

ALLOWED_EXT = {".png", ".jpg", ".jpeg"}


def _base_url(request) -> str:
    return f"{request.url.scheme}://{request.url.host}"


async def _current_user(request, session) -> User | None:
    payload = await get_token_visited_payload(request)
    if not payload:
        return None
    return await left_right_first(session, User, User.id, int(payload["user_id"]))


def _own_or_403(request, user):
    """Защита от IDOR: id из URL обязан совпадать с id из токена."""
    try:
        target_id = int(request.path_params["id"])
    except (KeyError, ValueError):
        return text_response(404, "Not found..!")
    if user is None or user.id != target_id:
        return text_response(403, "You are banned - this is not your account..!")
    return None


# ===== регистрация / вход =====


@auth.get("/register")
async def get_register(request):
    return templates.render_template("auth/register.html", request=request)


@auth.post("/register")
async def user_register(request):
    obj = form_data(request)
    name = obj.get("name", "").strip()
    email = obj.get("email", "").strip().lower()
    password = obj.get("password", "")

    if not name or not email or not password:
        return text_response(400, "name, email и password обязательны..!")
    if len(password) < 8:
        return text_response(400, "Пароль должен быть не короче 8 символов..!")

    async with async_session() as session:
        if await left_right_first(session, User, User.name, name):
            return text_response(400, "name already registered..!")
        if await left_right_first(session, User, User.email, email):
            return text_response(400, "email already registered..!")

        session.add(User(name=name, email=email, password=hash_password(password)))
        await session.commit()

    token = encode_email_verification(email)
    link = f"{_base_url(request)}/auth/email-verify?token={token}"
    try:
        await verify_mail(link, email)
    except Exception:
        # аккаунт создан — не роняем запрос из-за SMTP
        return messages_redirect(
            "Account created, but mail send failed. Use /auth/email-verify-resend..!"
        )
    return messages_redirect("Go to the specified email address..!")


@auth.get("/login")
async def get_login(request):
    return templates.render_template("auth/login.html", request=request)


@auth.post("/login")
async def post_login(request):
    obj = form_data(request)
    email = obj.get("email", "").strip().lower()
    password = obj.get("password", "")

    async with async_session() as session:
        user = await left_right_first(session, User, User.email, email)
        if not user:
            return text_response(400, "Invalid login (email)..!")
        if not user.email_verified:
            return text_response(
                401,
                "Электронная почта не подтверждена. Проверьте свою почту, чтобы пройти верификацию...!",
            )
        if not verify_password(password, user.password):
            return text_response(400, "Invalid (password)..!")

        user.last_login_date = datetime.now()
        await session.commit()
        token = encode_visited_token(user)

    response = redirect("/")
    # нативный API вместо ручного SimpleCookie-заголовка
    response.set_cookie(
        "visited",
        token,
        path="/",
        max_age=settings.AUTH_COOKIE_MAX_AGE,
        http_only=True,
        same_site="lax",
    )
    return response


# ===== обновление имени =====


@auth.get("/update-str/:id")
@visited()
async def get_user_update_str(request):
    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied
    return templates.render_template("auth/update.html", request=request, i=user)


@auth.post("/update-str/:id")
@visited()
async def user_update_str(request):
    obj = form_data(request)
    name = obj.get("name", "").strip()
    if not name:
        return text_response(400, "name обязателен..!")

    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied

        other = await left_right_first(session, User, User.name, name)
        if other and other.id != user.id:
            return text_response(400, "name already registered..!")

        # ORM-update вместо sqlalchemy_update: объект уже в сессии,
        # modified_at проставится через onupdate
        user.name = name
        await session.commit()
    return redirect(f"/auth/details/{user.id}")


# ===== аватар =====


@auth.get("/update-img/:id")
@visited()
async def get_user_update_img(request):
    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied
    return templates.render_template("auth/img.html", request=request, i=user)


@auth.post("/update-img/:id")
@visited()
async def user_update_img(request):
    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied

        # Robyn сам парсит multipart: files = {имя_файла: bytes}
        if not request.files:
            return text_response(400, "Файл не передан..!")

        file_name, data = next(iter(request.files.items()))
        ext = PurePosixPath(file_name).suffix.lower()
        if ext not in ALLOWED_EXT:
            return text_response(400, "Format files: (png, jpg, jpeg)..!")

        try:
            image = Image.open(io.BytesIO(data))
            image.verify()
            image = Image.open(
                io.BytesIO(data)
            )  # после verify() объект нужно переоткрыть
        except Exception:
            return text_response(400, "Повреждённое изображение..!")

        basewidth = 256
        wpercent = basewidth / float(image.size[0])
        hsize = int(float(image.size[1]) * wpercent)
        image = image.resize((basewidth, hsize), Image.Resampling.LANCZOS)
        if ext in (".jpg", ".jpeg") and image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        directory = img.upload_dir(user.email)
        directory.mkdir(parents=True, exist_ok=True)
        name = datetime.now().strftime("%d-%m-%y-%H-%M-%S")  # +секунды против коллизий
        file_path = directory / f"{name}{ext}"
        await asyncio.to_thread(image.save, file_path)

        # в БД — web-путь, а не "./static/..."
        user.file = "/" + file_path.relative_to(BASE_DIR).as_posix()
        await session.commit()
    return redirect(f"/auth/details/{user.id}")


@auth.get("/update-del/:id")
@visited()
async def get_del_bool(request):
    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied

        directory = img.upload_dir(user.email)
        all_img = []
        if directory.exists():
            all_img = [
                "/" + p.relative_to(BASE_DIR).as_posix()
                for p in sorted(directory.iterdir())
                if p.is_file()
            ]
    return templates.render_template(
        "auth/del_bool.html", request=request, i=user, all_img=all_img
    )


@auth.post("/update-del/:id")
@visited()
async def img_del_bool(request):
    form = form_lists(request)  # значения — списки: parse_qs, не parse_qsl

    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied

        directory = img.upload_dir(user.email).resolve()

        def safe_path(web_path: str) -> Path | None:
            # защита от path traversal: удалять можно только внутри каталога пользователя
            candidate = (BASE_DIR / web_path.lstrip("/")).resolve()
            if candidate.is_relative_to(directory) and candidate.is_file():
                return candidate
            return None

        if (
            form.get("del_bool") == ["on"] and user.file
        ):  # было == "on" (никогда не срабатывало)
            p = safe_path(user.file)
            if p:
                p.unlink()
            user.file = None

        for web_path in form.get("del_img", []):
            p = safe_path(web_path)
            if p:
                p.unlink()
                if user.file == web_path:
                    user.file = None

        await session.commit()
    return redirect(f"/auth/details/{user.id}")


# ===== выход =====


@auth.get("/logout")
@visited()
async def get_user_logout(request):
    async with async_session() as session:
        user = await _current_user(request, session)
    if user is None:
        return redirect("/auth/login")
    return templates.render_template("auth/logout.html", request=request, i=user)


@auth.post("/logout")
@visited()
async def user_logout(request):
    response = redirect("/auth/list")
    # delete_cookie у Response в 0.88 нет — удаляем через max_age=0
    response.set_cookie("visited", "", path="/", max_age=0)
    return response


# ===== подтверждение почты =====


@auth.get("/email-verify")
async def verify_email(request):
    return await mail_verify(request)


@auth.get("/email-verify-resend")
async def get_resend_email(request):
    return templates.render_template("auth/resend.html", request=request)


@auth.post("/email-verify-resend")
async def resend_email(request):
    obj = form_data(request)
    email = obj.get("email", "").strip().lower()

    async with async_session() as session:
        user = await left_right_first(session, User, User.email, email)

    if not user:
        return text_response(
            401, "Пользователь с таким адресом электронной почты не существует!"
        )
    if user.email_verified:
        return text_response(400, "Электронная почта уже проверена!")

    token = encode_email_verification(
        email
    )  # раньше scope отсутствовал — ссылка не работала
    link = f"Follow the link, confirm your email - {_base_url(request)}/auth/email-verify?token={token}"
    try:
        await verify_mail(link, email)
    except Exception:
        return text_response(502, "Не удалось отправить письмо. Попробуйте позже..!")
    return messages_redirect(
        "Go to the specified email address..!"
    )  # раньше return отсутствовал


# ===== сброс пароля =====


@auth.get("/reset-password")
async def get_reset_password(request):
    return templates.render_template("auth/reset-password.html", request=request)


@auth.post("/reset-password")
async def reset_password(request):
    obj = form_data(request)
    email = obj.get("email", "").strip().lower()

    async with async_session() as session:
        user = await left_right_first(session, User, User.email, email)
    if not user:
        return text_response(
            401, "Пользователь с таким адресом электронной почты не существует!"
        )

    token = await encode_reset_password(email)
    link = (
        f"Follow the link, confirm your email - "
        f"{_base_url(request)}/auth/reset-password-confirm?token={token}"
    )
    try:
        await verify_mail(link, email)
    except Exception:
        return text_response(502, "Не удалось отправить письмо. Попробуйте позже..!")
    return messages_redirect("Ok..! Link to password recovery. Check email")


@auth.get("/reset-password-confirm")
async def get_reset_password_confirm(request):
    return templates.render_template(
        "auth/reset-password-confirm.html", request=request
    )


@auth.post("/reset-password-confirm")
async def reset_password_confirm(request):
    email = await decode_reset_password(request)
    if not email:
        return text_response(
            400, "Ссылка недействительна или устарела. Запросите сброс пароля заново."
        )

    obj = form_data(request)
    password = obj.get("password", "")
    if len(password) < 8:
        return text_response(400, "Пароль должен быть не короче 8 символов..!")

    async with async_session() as session:
        user = await left_right_first(session, User, User.email, email)
        if not user:
            return text_response(
                400,
                "Недействительный пользователь..! Пожалуйста, создайте учетную запись",
            )
        user.password = hash_password(password)
        await session.commit()
    return redirect("/auth/login")


# ===== удаление аккаунта =====


@auth.get("/delete/:id")  # было "/delete/{:id}" — маршрут не матчился
@visited()
async def get_user_delete(request):
    async with async_session() as session:
        user = await _current_user(request, session)
        denied = _own_or_403(request, user)
        if denied:
            return denied
    return templates.render_template("auth/delete.html", request=request, i=user)


@auth.post("/delete/:id")
@visited()
async def user_delete(request):
    async with async_session() as session:
        user = await _current_user(
            request, session
        )  # раньше i использовался до присваивания
        denied = _own_or_403(request, user)
        if denied:
            return denied
        email = user.email
        await session.delete(user)
        await session.commit()

    await img.del_user(email)
    response = redirect("/auth/list")
    response.set_cookie("visited", "", path="/", max_age=0)
    return response


# ===== списки / детали =====


@auth.get("/list")
async def user_list(request):
    async with async_session() as session:
        result = await in_all(session, User)
    return templates.render_template("auth/list.html", request=request, result=result)


@auth.get("/details/:id")
async def get_user_detail(request):
    try:
        id = int(request.path_params["id"])
    except (KeyError, ValueError):
        return redirect("/auth/list")

    async with async_session() as session:
        i = await left_right_first(session, User, User.id, id)
    if i is None:
        return redirect("/auth/list")
    return templates.render_template("auth/details.html", request=request, i=i)
