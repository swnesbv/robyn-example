from __future__ import annotations

from datetime import datetime

from db_config.settings import settings
from db_config.storage_config import async_session

from options_select.opt_slc import templates, form_data, redirect, text_response
from account.opt_slc import visited, get_id_token_visited

from .models import Recording
from .repository import upcoming, by_id, free_hours
from .router import schedule


@schedule.get("/select")
async def sch_select(request):
    async with async_session() as session:
        result = await upcoming(session)
    return templates.render_template(
        "schedule/select.html", request=request, result=result
    )


@schedule.get("/detail/:id")
async def sch_detail(request):
    try:
        id = int(request.path_params["id"])
    except (KeyError, ValueError):
        return redirect("/schedule/select")

    async with async_session() as session:
        result = await by_id(session, id)
        if result is None:  # раньше result.occupied -> AttributeError
            return redirect("/schedule/select")
        obj_list = free_hours(result)  # работает и при hours=None, и при occupied=None

    return templates.render_template(
        "schedule/detail.html", request=request, result=result, obj_list=obj_list
    )


@schedule.post("/detail/:id")
@visited()
async def post_sch_detail(request):
    owner = await get_id_token_visited(request)
    try:
        id = int(request.path_params["id"])
    except (KeyError, ValueError):
        return redirect("/schedule/select")

    qsl = form_data(request)
    try:
        record_d = datetime.strptime(qsl["date"].split(" ")[0], settings.DATE).date()
        record_h = datetime.strptime(qsl["hour"], settings.TIME_FORMAT).time()
    except (KeyError, ValueError):
        return text_response(400, "Неверные дата/время..!")

    async with async_session() as session:
        sch = await by_id(session, id, lock=True)
        if sch is None:
            return redirect("/schedule/select")
        if record_h not in (sch.hours or []):
            return text_response(400, "Этого часа нет в расписании..!")
        if record_h in (sch.occupied or []):
            return text_response(400, "Этот час уже занят..!")

        session.add(
            Recording(owner=owner, to_schedule=id, record_d=record_d, record_h=record_h)
        )
        # вместо func.array_cat (datetime-значения + NULL-проблемы) — список на Python;
        # присваивание нового списка гарантированно помечает атрибут изменённым
        sch.occupied = sorted(set(sch.occupied or []) | {record_h})
        await session.commit()

    return redirect("/")
