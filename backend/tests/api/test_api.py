
import pytest
from fastapi.testclient import TestClient

from endurance import main


@pytest.fixture
def client():
    if not hasattr(main, "app"):
        pytest.fail("Start by defining the FastAPI application as app in main.py.", pytrace=False)
    return TestClient(main.app)


def test_health(client):
    response = client.get("/api/health")

    assert response.status_code == 200, response.text
    assert response.json() == {"status": "ok"}
