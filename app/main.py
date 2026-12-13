from datetime import datetime, timezone
from uuid import UUID, uuid4
from asyncpg import PostgresError

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import engine
from app.schemas import ActionData, ActionsOut, ErrorOut, HealthOut, HistoryOut, TourCreate, TourList, TourOut
from app.states import STATES
from app.tables import STATUSES, history, requests


app = FastAPI(title="Турагентство", responses={422: {"model": ErrorOut}})
PATH = "/api/v1/tour-requests"
ERRORS = {403: "forbidden", 404: "not_found", 409: "invalid_action", 422: "validation_error", 503: "db_unavailable"}


#единый формат ошибок
@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={
        "error": ERRORS.get(exc.status_code, "http_error"), "detail": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={"error": "validation_error", "detail": str(exc.errors())})


@app.exception_handler(SQLAlchemyError)
@app.exception_handler(OSError)
@app.exception_handler(PostgresError)
async def database_error(request, exc):
    return JSONResponse(status_code=503, content={"error": "db_unavailable", "detail": "База данных недоступна"})


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": "Внутренняя ошибка"})


async def get_item(conn, item_id, lock=False):
    query = select(requests).where(requests.c.id == item_id)
    if lock:
        query = query.with_for_update()
    result = await conn.execute(query)
    item = result.mappings().first()
    if item is None:
        raise HTTPException(404, "Заявка не найдена")
    return dict(item)


async def add_history(conn, item, action, previous, role, actor, comment=None):
    await conn.execute(insert(history).values(
        request_id=item["id"], action=action, from_status=previous, to_status=item["status"],
        actor_role=role, actor=actor, comment=comment))


#регистрация заявки и первой записи истории
@app.post(PATH, response_model=TourOut, status_code=201)
async def create(data: TourCreate, x_role: str = Header(min_length=1),
                 x_actor: str = Header(min_length=1, max_length=100)):
    if x_role != "client":
        raise HTTPException(403, "Создать заявку может только клиент")
    async with engine.begin() as conn:
        item_id = uuid4()
        result = await conn.execute(insert(requests).values(
            id=item_id, number="TR-" + item_id.hex.upper(), status="registered",
            **data.model_dump()).returning(requests))
        item = dict(result.mappings().one())
        await add_history(conn, item, "create", None, x_role, x_actor)
    return item


@app.get(PATH, response_model=TourList)
async def list_items(status: list[str] | None = Query(default=None), created_from: datetime | None = None,
                     created_to: datetime | None = None, destination: str | None = None,
                     limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
    filters = []
    if status:
        if set(status) - set(STATUSES):
            raise HTTPException(422, "Неизвестный статус")
        filters.append(requests.c.status.in_(status))
    if created_from and created_from.tzinfo is None:
        created_from = created_from.replace(tzinfo=timezone.utc)
    if created_to and created_to.tzinfo is None:
        created_to = created_to.replace(tzinfo=timezone.utc)
    if created_from and created_to and created_from > created_to:
        raise HTTPException(422, "Неверный диапазон дат")
    if created_from:
        filters.append(requests.c.created_at >= created_from)
    if created_to:
        filters.append(requests.c.created_at <= created_to)
    if destination:
        filters.append(requests.c.destination == destination)
    async with engine.connect() as conn:
        total = await conn.scalar(select(func.count()).select_from(requests).where(*filters))
        result = await conn.execute(select(requests).where(*filters).order_by(
            requests.c.created_at.desc(), requests.c.id).limit(limit).offset(offset))
        items = [dict(row) for row in result.mappings()]
    return {"items": items, "total": total}


@app.get(PATH + "/{item_id}", response_model=TourOut)
async def read(item_id: UUID):
    async with engine.connect() as conn:
        return await get_item(conn, item_id)


@app.get(PATH + "/{item_id}/actions", response_model=ActionsOut)
async def available_actions(item_id: UUID, x_role: str = Header(min_length=1)):
    async with engine.connect() as conn:
        item = await get_item(conn, item_id)
    state = STATES[item["status"]]()
    return {"actions": [action for action, role in state.actions.items() if role == x_role]}


#выполнение действия и добавление истории в одной транзакции
@app.post(PATH + "/{item_id}/actions/{action}", response_model=TourOut)
async def execute(item_id: UUID, action: str, data: ActionData, x_role: str = Header(min_length=1),
                  x_actor: str = Header(min_length=1, max_length=100)):
    async with engine.begin() as conn:
        item = await get_item(conn, item_id, lock=True)
        previous = item["status"]
        changes = STATES[previous]().execute(item, action, x_role, data)
        result = await conn.execute(update(requests).where(requests.c.id == item_id).values(
            **changes, updated_at=func.now()).returning(requests))
        item = dict(result.mappings().one())
        await add_history(conn, item, action, previous, x_role, x_actor, data.comment)
    return item


@app.get(PATH + "/{item_id}/history", response_model=list[HistoryOut])
async def read_history(item_id: UUID):
    async with engine.connect() as conn:
        await get_item(conn, item_id)
        result = await conn.execute(select(history).where(history.c.request_id == item_id).order_by(history.c.id))
        return [dict(row) for row in result.mappings()]


@app.get("/health", response_model=HealthOut)
async def health():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ok", "db": "ok"}
