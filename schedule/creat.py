from __future__ import annotations

from datetime import datetime

from db_config.settings import settings
from db_config.storage_config import async_session

from options_select.opt_slc import (
    templates,
    form_data,
    form_lists,
    left_right_first,
    redirect,
    text_response,
)
from account.opt_slc import visited, get_id_token_visited

from .models import Schedule
from .router import schedule


@schedule.get("/creat")
@visited()
async def get_creat(request):
    return templates.render_template("schedule/creat.html", request=request)


@schedule.post("/creat")
@visited()  # раньше owner=None -> IntegrityError по NOT NULL FK
async def post_creat(request):
    owner = await get_id_token_visited(request)
    qsl = form_data(request)
    qs = form_lists(request)

    title = qsl.get("title", "").strip()
    description = qsl.get("description", "").strip()
    if not title or not qsl.get("start") or not qsl.get("end"):
        return text_response(400, "Заполните title, start и end..!")

    try:
        start = datetime.strptime(qsl["start"], settings.DATE_T)
        end = datetime.strptime(qsl["end"], settings.DATE_T)
    except ValueError:
        return text_response(400, "Неверный формат даты..!")
    if end <= start:
        return text_response(400, "end должен быть позже start..!")

    hour_list = []
    for v in qs.get("list", []):
        if not v:
            continue
        try:
            hour_list.append(datetime.strptime(v, settings.DATE_T).time())
        except ValueError:
            return text_response(400, "Неверный формат часа..!")

    async with async_session() as session:
        if await left_right_first(session, Schedule, Schedule.title, title):
            return text_response(
                400, "title уже занят..!"
            )  # unique: раньше IntegrityError 500

        session.add(
            Schedule(
                title=title,
                description=description,
                owner=owner,
                st_hour=start,
                en_hour=end,
                hours=sorted(set(hour_list)) or None,
            )
        )
        await session.commit()

    return redirect("/")
