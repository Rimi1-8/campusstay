import pytest
from fastapi.testclient import TestClient

from backend.api import create_app
from backend.seed import DEMO_PASSWORD, seed_demo


@pytest.fixture
def client(tmp_path):
    app = create_app(
        f"sqlite:///{(tmp_path / 'test.db').as_posix()}", tmp_path / "uploads", "test-secret-key-for-tests-only-at-least-32-characters", demo_mode=True
    )
    with TestClient(app) as connection:
        seed_demo(app.state.engine)
        yield connection


@pytest.fixture
def headers(client):
    result = {}
    for role in ["student", "owner", "admin"]:
        response = client.post("/api/auth/login", json={"email": f"{role}@example.com", "password": DEMO_PASSWORD})
        assert response.status_code == 200
        result[role] = {"Authorization": f"Bearer {response.json()['access_token']}"}
    return result


@pytest.fixture
def listing_payload():
    return {
        "campus_id": 1,
        "name": "New Student Home",
        "description": "A comfortable student property with a quiet study area.",
        "address": "12 Test Street, Pune",
        "locality": "Test Locality",
        "latitude": 18.53,
        "longitude": 73.86,
        "property_type": "PG",
        "accommodation_for": "Everyone",
        "amenities": ["Wi-Fi", "Study area"],
        "rules": "No smoking.",
        "curfew": "No curfew",
        "notice_days": 30,
        "contact_name": "Test Owner",
        "contact_phone": "+919876543210",
        "contact_consent": True,
        "extra_cost_note": "Electricity billed separately.",
        "rooms": [
            {
                "label": "Twin sharing",
                "sharing": 2,
                "rent": 6000,
                "monthly_charges": 1000,
                "deposit": 6000,
                "one_time_fee": 500,
                "total_beds": 10,
                "available_beds": 3,
                "available_from": "2026-01-01",
            }
        ],
    }
