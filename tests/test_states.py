import pytest
from fastapi import HTTPException

from app.schemas import ActionData
from app.states import STATES
from app.tables import STATUSES


def apply(item, action, role, **fields):
    item.update(STATES[item["status"]]().execute(item, action, role, ActionData(**fields)))


def test_state_success():
    item = {"status": "registered", "budget": 120000, "price": None}
    apply(item, "start_review", "manager")
    apply(item, "request_revision", "manager")
    apply(item, "start_review", "manager", budget=130000)
    apply(item, "start_checks", "manager", price=100000)
    apply(item, "operator_check", "operator", tour_available=True)
    apply(item, "budget_check", "manager")
    apply(item, "finish_checks", "system")
    assert item["status"] == "approved"
    apply(item, "offer", "manager")
    apply(item, "confirm_payment", "accounting", paid_amount=100000)
    apply(item, "complete", "system")
    assert item["status"] == "completed"


@pytest.mark.parametrize("price,available", [(150000, True), (100000, False), (150000, False)])
def test_state_rejection(price, available):
    item = {"status": "review", "budget": 120000}
    apply(item, "start_checks", "manager", price=price)
    apply(item, "budget_check", "manager")
    apply(item, "operator_check", "operator", tour_available=available)
    apply(item, "finish_checks", "system")
    assert item["status"] == "rejected"


def test_state_guards():
    item = {"status": "review", "budget": 120000}
    apply(item, "start_checks", "manager", price=100000)
    with pytest.raises(HTTPException) as exc:
        apply(item, "finish_checks", "system")
    assert exc.value.status_code == 422
    with pytest.raises(HTTPException) as exc:
        apply(item, "budget_check", "client")
    assert exc.value.status_code == 403
    assert item["status"] == "checking"


@pytest.mark.parametrize("action,role,final", [("expire", "system", "expired"), ("cancel", "client", "cancelled")])
def test_state_payment_endings(action, role, final):
    item = {"status": "awaiting_payment", "price": 100000}
    apply(item, action, role)
    assert item["status"] == final
    assert not STATES[final]().actions


def test_state_classes():
    assert set(STATES) == set(STATUSES)
    assert len(set(STATES.values())) == 11
    assert all(not STATES[s]().actions for s in ("completed", "rejected", "expired", "cancelled"))
