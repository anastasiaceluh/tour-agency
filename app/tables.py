from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Integer,
    MetaData, String, Table, Uuid, func,
)


STATUSES = (
    "registered", "review", "revision", "checking", "approved", "awaiting_payment",
    "paid", "completed", "rejected", "expired", "cancelled",
)
metadata = MetaData()

#описание таблицы заявок без классовой модели
requests = Table(
    "tour_requests", metadata,
    Column("id", Uuid, primary_key=True),
    Column("number", String(40), nullable=False, unique=True),
    Column("status", String(30), nullable=False, index=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Column("client_name", String(100), nullable=False),
    Column("destination", String(100), nullable=False),
    Column("departure_date", Date, nullable=False),
    Column("tourists", Integer, nullable=False),
    Column("budget", Integer, nullable=False),
    Column("price", Integer),
    Column("paid_amount", Integer, nullable=False, server_default="0"),
    Column("budget_ok", Boolean),
    Column("tour_available", Boolean),
    CheckConstraint("status IN " + str(STATUSES), name="valid_status"),
    CheckConstraint("tourists > 0 AND budget > 0 AND paid_amount >= 0", name="valid_amounts"),
    CheckConstraint("price > 0", name="valid_price"),
)

#описание таблицы истории
history = Table(
    "history", metadata,
    Column("id", Integer, primary_key=True),
    Column("request_id", Uuid, ForeignKey("tour_requests.id"), nullable=False, index=True),
    Column("action", String(40), nullable=False),
    Column("from_status", String(30)),
    Column("to_status", String(30), nullable=False),
    Column("actor_role", String(30), nullable=False),
    Column("actor", String(100), nullable=False),
    Column("comment", String(500)),
    Column("occurred_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
