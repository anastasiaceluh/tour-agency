from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)
PATH = "/api/v1/tour-requests"


def headers(role):
    return {"X-Role": role, "X-Actor": "Test"}


@pytest.fixture
def item():
    #создаём отдельную заявку для каждого теста
    response = client.post(PATH, headers=headers("client"), json={
        "client_name": "Иван Иванов", "destination": "Турция", "departure_date": "2027-06-15",
        "tourists": 2, "budget": 120000})
    assert response.status_code == 201, response.text
    return response.json()


def action(item, name, role, data=None):
    return client.post(f"{PATH}/{item['id']}/actions/{name}", headers=headers(role), json=data or {})


def checking(item, price=100000):
    assert action(item, "start_review", "manager").json()["status"] == "review"
    assert action(item, "start_checks", "manager", {"price": price}).json()["status"] == "checking"


def ready_to_pay(item):
    checking(item)
    assert action(item, "budget_check", "manager").status_code == 200
    assert action(item, "operator_check", "operator", {"tour_available": True}).status_code == 200
    assert action(item, "finish_checks", "system").json()["status"] == "approved"
    assert action(item, "offer", "manager").json()["status"] == "awaiting_payment"


def test_create(item):
    assert item["status"] == "registered"
    assert item["price"] is None
    assert client.get(f"{PATH}/{item['id']}").json() == item
    records = client.get(f"{PATH}/{item['id']}/history").json()
    assert len(records) == 1
    assert records[0]["from_status"] is None
    assert records[0]["action"] == "create"
    assert records[0]["to_status"] == "registered"


def test_start_review(item):
    response = action(item, "start_review", "manager")
    assert response.status_code == 200
    assert response.json()["status"] == "review"
    assert action(item, "start_checks", "manager").status_code == 422


def test_invalid_action(item):
    response = action(item, "complete", "system")
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_action"
    assert action(item, "cancel", "client").status_code == 409


def test_wrong_role(item):
    response = action(item, "start_review", "client")
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_revision(item):
    action(item, "start_review", "manager")
    assert action(item, "request_revision", "manager", {"comment": "Уточнить бюджет"}).json()["status"] == "revision"
    assert action(item, "start_review", "manager").status_code == 422
    result = action(item, "start_review", "manager", {"budget": 130000})
    assert result.json()["budget"] == 130000
    assert result.json()["status"] == "review"


def test_parallel_and_success(item):
    checking(item)
    assert client.get(f"{PATH}/{item['id']}/actions", headers=headers("system")).json() == {"actions": ["finish_checks"]}
    assert action(item, "finish_checks", "system").status_code == 422
    assert action(item, "operator_check", "operator", {"tour_available": True}).json()["status"] == "checking"
    assert action(item, "finish_checks", "system").status_code == 422
    assert action(item, "budget_check", "manager").json()["status"] == "checking"
    assert action(item, "budget_check", "manager").status_code == 422
    assert action(item, "finish_checks", "system").json()["status"] == "approved"
    assert action(item, "confirm_payment", "accounting", {"paid_amount": 100000}).status_code == 409
    assert action(item, "offer", "manager").json()["status"] == "awaiting_payment"
    assert action(item, "confirm_payment", "accounting", {"paid_amount": 90000}).status_code == 422
    assert action(item, "confirm_payment", "accounting", {"paid_amount": 100000}).json()["status"] == "paid"
    assert action(item, "complete", "system").json()["status"] == "completed"
    assert client.get(f"{PATH}/{item['id']}/actions", headers=headers("system")).json() == {"actions": []}
    records = client.get(f"{PATH}/{item['id']}/history").json()
    assert [r["action"] for r in records] == ["create", "start_review", "start_checks", "operator_check",
        "budget_check", "finish_checks", "offer", "confirm_payment", "complete"]


@pytest.mark.parametrize("price,available", [(150000, True), (100000, False)])
def test_rejected(item, price, available):
    checking(item, price)
    action(item, "budget_check", "manager")
    action(item, "operator_check", "operator", {"tour_available": available})
    assert action(item, "finish_checks", "system").json()["status"] == "rejected"
    assert action(item, "offer", "manager").status_code == 409


def test_expire(item):
    ready_to_pay(item)
    assert action(item, "expire", "system").json()["status"] == "expired"


def test_cancel_payment(item):
    ready_to_pay(item)
    assert action(item, "cancel", "client").json()["status"] == "cancelled"


def test_list_and_missing(item):
    result = client.get(PATH, params=[("status", "registered"), ("status", "review"), ("destination", "Турция"), ("limit", 1)])
    assert result.status_code == 200
    assert result.json()["total"] >= 1
    assert len(result.json()["items"]) == 1
    assert client.get(f"{PATH}/{uuid4()}").status_code == 404
    assert client.get(PATH, params={"limit": 101}).json()["error"] == "validation_error"
