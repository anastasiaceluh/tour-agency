from fastapi.testclient import TestClient
from app.main import app


def test_branch_protection():
    #проверяем наличие программного интерфейса
    with TestClient(app) as client:
        response = client.get("/openapi.json")
        assert response.status_code == 200
        assert "/api/v1/tour-requests" in response.json()["paths"]