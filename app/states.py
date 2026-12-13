from fastapi import HTTPException


#общие правила выполнения действий
class State:
    actions = {}

    def execute(self, item, action, role, data):
        if action not in self.actions:
            raise HTTPException(409, "Действие недоступно в текущем состоянии")
        if self.actions[action] != role:
            raise HTTPException(403, "Роль не может выполнить действие")
        fields = data.model_dump(exclude_unset=True, exclude={"comment"})
        allowed = {
            "start_checks": {"price"},
            "operator_check": {"tour_available"},
            "confirm_payment": {"paid_amount"},
        }.get(action, set())
        if action == "start_review" and item["status"] == "revision":
            allowed = {"client_name", "destination", "departure_date", "tourists", "budget"}
        if set(fields) - allowed or any(value is None for value in fields.values()):
            raise HTTPException(422, "Недопустимые поля действия")
        return getattr(self, action)(item, fields)


class RegisteredState(State):
    actions = {"start_review": "manager"}

    def start_review(self, item, fields):
        return {"status": "review"}


class ReviewState(State):
    actions = {"request_revision": "manager", "start_checks": "manager"}

    def request_revision(self, item, fields):
        return {"status": "revision"}

    def start_checks(self, item, fields):
        #стоимость указывает менеджер после подбора тура
        if "price" not in fields:
            raise HTTPException(422, "Укажите стоимость подобранного тура")
        return {"status": "checking", "price": fields["price"],
                "budget_ok": None, "tour_available": None}


class RevisionState(State):
    actions = {"start_review": "manager"}

    def start_review(self, item, fields):
        #принимаем исправленные данные клиента
        if not fields:
            raise HTTPException(422, "Передайте исправленные данные заявки")
        return {**fields, "status": "review"}


class CheckingState(State):
    actions = {"budget_check": "manager", "operator_check": "operator", "finish_checks": "system"}

    def budget_check(self, item, fields):
        if item["budget_ok"] is not None:
            raise HTTPException(422, "Стоимость уже проверена")
        return {"budget_ok": item["price"] <= item["budget"]}

    def operator_check(self, item, fields):
        if item["tour_available"] is not None or "tour_available" not in fields:
            raise HTTPException(422, "Нужен новый ответ о наличии мест")
        return {"tour_available": fields["tour_available"]}

    def finish_checks(self, item, fields):
        #обе параллельные проверки должны завершиться
        if item["budget_ok"] is None or item["tour_available"] is None:
            raise HTTPException(422, "Обе проверки должны быть завершены")
        if item["budget_ok"] and item["tour_available"]:
            return {"status": "approved"}
        return {"status": "rejected"}


class ApprovedState(State):
    actions = {"offer": "manager"}

    def offer(self, item, fields):
        return {"status": "awaiting_payment"}


class AwaitingPaymentState(State):
    actions = {"confirm_payment": "accounting", "expire": "system", "cancel": "client"}

    def confirm_payment(self, item, fields):
        if fields.get("paid_amount", 0) < item["price"]:
            raise HTTPException(422, "Оплата меньше стоимости тура")
        return {"status": "paid", "paid_amount": fields["paid_amount"]}

    def expire(self, item, fields):
        #таймер на 48 часов моделируется действием системы
        return {"status": "expired"}

    def cancel(self, item, fields):
        return {"status": "cancelled"}


class PaidState(State):
    actions = {"complete": "system"}

    def complete(self, item, fields):
        return {"status": "completed"}


class CompletedState(State):
    pass


class RejectedState(State):
    pass


class ExpiredState(State):
    pass


class CancelledState(State):
    pass


#выбор класса по текущему статусу
STATES = {
    "registered": RegisteredState, "review": ReviewState, "revision": RevisionState,
    "checking": CheckingState, "approved": ApprovedState, "awaiting_payment": AwaitingPaymentState,
    "paid": PaidState, "completed": CompletedState, "rejected": RejectedState,
    "expired": ExpiredState, "cancelled": CancelledState,
}
