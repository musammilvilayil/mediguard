from app.database.connection import get_db
from sqlalchemy.exc import OperationalError


def test_health_reports_database_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_database_outage_is_a_retryable_error(client):
    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    client.app.dependency_overrides[get_db] = broken_db
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["code"] == "database_unavailable"
    assert response.json()["retryable"] is True
    assert "connection refused" not in response.text


def test_only_the_frontend_origin_is_allowed(client):
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    other = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers
