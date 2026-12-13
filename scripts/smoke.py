import time

import httpx


#ожидание запуска приложения
base = "http://127.0.0.1:8000"
for _ in range(60):
    try:
        if httpx.get(base + "/health", timeout=3).status_code == 200:
            break
    except httpx.RequestError:
        pass
    time.sleep(2)
else:
    raise SystemExit("health failed")

#создание заявки и отправка на рассмотрение
headers = {"X-Role": "client", "X-Actor": "Smoke test"}
path = base + "/api/v1/tour-requests"
response = httpx.post(path, headers=headers, json={
    "client_name": "Иван Иванов", "destination": "Турция", "departure_date": "2027-06-15",
    "tourists": 2, "budget": 120000})
assert response.status_code == 201 and response.json()["status"] == "registered", response.text
item_id = response.json()["id"]
response = httpx.post(f"{path}/{item_id}/actions/start_review", headers={"X-Role": "manager", "X-Actor": "Smoke test"}, json={})
assert response.status_code == 200 and response.json()["status"] == "review", response.text
print("Smoke test passed")
