from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


Text = Annotated[str, Field(min_length=1, max_length=100)]
Money = Annotated[int, Field(gt=0, le=100000000)]
Tourists = Annotated[int, Field(gt=0, le=100)]


#данные новой заявки
class TourCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    client_name: Text
    destination: Text
    departure_date: date
    tourists: Tourists
    budget: Money


#данные для выполнения действия
class ActionData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    comment: str | None = Field(default=None, max_length=500)
    client_name: Text | None = None
    destination: Text | None = None
    departure_date: date | None = None
    tourists: Tourists | None = None
    budget: Money | None = None
    price: Money | None = None
    tour_available: bool | None = None
    paid_amount: int | None = Field(default=None, ge=0, le=100000000)


class TourOut(TourCreate):
    id: UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    price: int | None
    paid_amount: int
    budget_ok: bool | None
    tour_available: bool | None


class TourList(BaseModel):
    items: list[TourOut]
    total: int


class HistoryOut(BaseModel):
    id: int
    request_id: UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime


class ActionsOut(BaseModel):
    actions: list[str]


class HealthOut(BaseModel):
    status: str
    db: str


class ErrorOut(BaseModel):
    error: str
    detail: str
