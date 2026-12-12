from datetime import date, datetime, timedelta, timezone
from io import BytesIO

import jwt
import pytest
from PIL import Image
from sqlmodel import Session, select

from backend.models import Property, Room, User
from backend.seed import DEMO_PASSWORD, seed_demo


def test_health_and_demo_seeding_is_idempotent(client):
    assert client.get("/health").json()["status"] == "ok"
    assert seed_demo(client.app.state.engine) is False
    assert len(client.get("/api/campuses").json()) == 3


def test_registration_hashes_password_and_rejects_duplicate(client):
    payload = {"name": "New Student", "email": " NEW@EXAMPLE.COM ", "password": "strong-password", "role": "student"}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    assert response.json()["user"]["email"] == "new@example.com"
    assert "password_hash" not in response.json()["user"]
    with Session(client.app.state.engine) as session:
        user = session.exec(select(User).where(User.email == "new@example.com")).one()
        assert user.password_hash.startswith("$argon2")
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_users_cannot_register_as_admin(client):
    assert (
        client.post("/api/auth/register", json={"name": "Fake Admin", "email": "fake@example.com", "password": "strong-password", "role": "admin"}).status_code
        == 422
    )


def test_login_and_authentication_fail_closed(client, headers):
    assert client.post("/api/auth/login", json={"email": "owner@example.com", "password": "incorrect"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer forged"}).status_code == 401
    assert client.get("/api/auth/me", headers=headers["student"]).json()["role"] == "student"


def test_expired_token_is_rejected(client):
    token = jwt.encode(
        {
            "sub": "1",
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
            "iss": "campusstay",
            "aud": "campusstay-api",
        },
        "test-secret-key-for-tests-only-at-least-32-characters",
        algorithm="HS256",
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_pending_listings_are_private(client, headers):
    assert client.get("/api/listings/8").status_code == 404
    assert client.get("/api/listings/8", headers=headers["student"]).status_code == 404
    assert client.get("/api/listings/8", headers=headers["owner"]).status_code == 200
    assert all(item["id"] != 8 for item in client.get("/api/listings").json()["items"])


def test_student_cannot_create_or_moderate(client, headers, listing_payload):
    assert client.post("/api/owner/listings", json=listing_payload, headers=headers["student"]).status_code == 403
    assert client.patch("/api/admin/listings/1", json={"status": "approved"}, headers=headers["owner"]).status_code == 403
    assert client.get("/api/admin/reports", headers=headers["student"]).status_code == 403


def test_other_owner_cannot_change_listing(client, listing_payload):
    result = client.post(
        "/api/auth/register", json={"name": "Other Owner", "email": "other@example.com", "password": "a-long-password", "role": "owner"}
    ).json()
    other = {"Authorization": f"Bearer {result['access_token']}"}
    assert client.put("/api/owner/listings/1", json=listing_payload, headers=other).status_code == 403
    assert (
        client.post(
            "/api/owner/listings/1/availability", json={"rooms": [{"room_id": 1, "available_beds": 1, "available_from": "2026-01-01"}]}, headers=other
        ).status_code
        == 403
    )
    assert client.delete("/api/owner/listings/1", headers=other).status_code == 403


def test_listing_review_and_archive_workflow(client, headers, listing_payload):
    created = client.post("/api/owner/listings", headers=headers["owner"], json=listing_payload)
    assert created.status_code == 201
    listing = created.json()
    assert listing["status"] == "pending"
    assert listing["best_room"]["monthly_total"] == 7000
    assert listing["best_room"]["move_in_total"] == 13500
    property_id = listing["id"]
    assert client.get(f"/api/listings/{property_id}").status_code == 404
    assert client.patch(f"/api/admin/listings/{property_id}", headers=headers["admin"], json={"status": "approved"}).status_code == 200
    assert client.get(f"/api/listings/{property_id}").status_code == 200
    assert client.delete(f"/api/owner/listings/{property_id}", headers=headers["owner"]).status_code == 204
    assert client.get(f"/api/listings/{property_id}", headers=headers["owner"]).status_code == 404


def test_edit_preserves_confirmation_and_requeues(client, headers):
    old = client.get("/api/listings/4", headers=headers["owner"]).json()
    payload = {
        key: old[key]
        for key in [
            "campus_id",
            "name",
            "description",
            "address",
            "locality",
            "latitude",
            "longitude",
            "property_type",
            "accommodation_for",
            "amenities",
            "rules",
            "curfew",
            "notice_days",
            "contact_name",
            "contact_phone",
            "extra_cost_note",
        ]
    }
    payload["contact_consent"] = True
    payload["name"] = "Updated name"
    payload["rooms"] = [
        {key: value for key, value in room.items() if key not in {"property_id", "confirmed_at", "monthly_total", "move_in_total", "is_stale"}}
        for room in old["rooms"]
    ]
    updated = client.put("/api/owner/listings/4", json=payload, headers=headers["owner"]).json()
    assert updated["status"] == "pending"
    assert updated["rooms"][0]["confirmed_at"] == old["rooms"][0]["confirmed_at"]
    assert updated["rooms"][0]["is_stale"] is True


def test_confirm_vacancies_refreshes_timestamp_not_approval(client, headers):
    old = client.get("/api/listings/4").json()
    room = old["rooms"][0]
    response = client.post(
        "/api/owner/listings/4/availability",
        headers=headers["owner"],
        json={"rooms": [{"room_id": room["id"], "available_beds": 1, "available_from": "2026-01-01"}]},
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "approved"
    assert updated["rooms"][0]["is_stale"] is False
    assert updated["rooms"][0]["available_beds"] == 1


@pytest.mark.parametrize("change", ["beds", "phone", "consent", "campus", "amenity", "negative", "room_id", "duplicate_room"])
def test_invalid_listings_rejected(client, headers, listing_payload, change):
    if change == "beds":
        listing_payload["rooms"][0]["available_beds"] = 20
    elif change == "phone":
        listing_payload["contact_phone"] = "not-a-number"
    elif change == "consent":
        listing_payload["contact_consent"] = False
    elif change == "campus":
        listing_payload["campus_id"] = 999
    elif change == "amenity":
        listing_payload["amenities"] = ["Not an amenity"]
    elif change == "negative":
        listing_payload["rooms"][0]["rent"] = -100
    elif change == "room_id":
        listing_payload["rooms"][0]["id"] = 1
    else:
        listing_payload["rooms"][0]["id"] = 1
        listing_payload["rooms"].append(dict(listing_payload["rooms"][0]))
    assert client.post("/api/owner/listings", headers=headers["owner"], json=listing_payload).status_code == 422


def test_room_budget_sharing_and_vacancy_filters_match_the_same_room(client, headers, listing_payload):
    # An affordable full room plus an expensive vacant room must NOT satisfy a low-budget vacancy search.
    cheap = listing_payload["rooms"][0]
    cheap.update(rent=1000, monthly_charges=0, available_beds=0)
    expensive = {**cheap, "label": "Expensive vacant room", "rent": 20000, "available_beds": 2}
    listing_payload["rooms"].append(expensive)
    item = client.post("/api/owner/listings", headers=headers["owner"], json=listing_payload).json()
    client.patch(f"/api/admin/listings/{item['id']}", headers=headers["admin"], json={"status": "approved"})
    result = client.get("/api/listings", params={"max_monthly": 2000, "available_only": True}).json()
    assert result["total"] == 0
    result = client.get("/api/listings", params={"max_monthly": 2000, "available_only": False}).json()
    assert result["total"] == 1


def test_search_combines_distance_amenities_dates_and_freshness(client):
    result = client.get(
        "/api/listings",
        params={
            "campus_id": 1,
            "amenities": "Wi-Fi",
            "fresh_only": True,
            "max_distance_km": 1,
            "max_monthly": 9000,
            "sort": "price",
            "available_by": (date.today() + timedelta(days=30)).isoformat(),
        },
    ).json()
    assert result["total"] > 0
    for item in result["items"]:
        assert item["distance_km"] <= 1
        assert "Wi-Fi" in item["amenities"]
        assert all(not room["is_stale"] and room["monthly_total"] <= 9000 for room in item["rooms"])


def test_pagination_is_stable_and_query_is_literal(client):
    first = client.get("/api/listings", params={"page": 1, "page_size": 2, "sort": "price"}).json()
    second = client.get("/api/listings", params={"page": 2, "page_size": 2, "sort": "price"}).json()
    assert first["total"] == second["total"]
    assert len(first["items"]) == 2
    assert not {item["id"] for item in first["items"]} & {item["id"] for item in second["items"]}
    assert client.get("/api/listings", params={"q": "%"}).json()["total"] == 0
    assert client.get("/api/listings", params={"page": 0}).status_code == 422


def test_favourites_are_idempotent_and_account_scoped(client, headers):
    for _ in range(2):
        assert client.put("/api/favourites/1", headers=headers["student"]).status_code == 204
    assert len(client.get("/api/favourites", headers=headers["student"]).json()) == 1
    assert client.get("/api/favourites", headers=headers["owner"]).json() == []
    client.patch("/api/admin/listings/1", headers=headers["admin"], json={"status": "hidden", "note": "Checking inaccurate information"})
    assert client.get("/api/favourites", headers=headers["student"]).json() == []
    assert client.delete("/api/favourites/1", headers=headers["student"]).status_code == 204


def test_reports_require_login_and_can_be_resolved(client, headers):
    payload = {"reason": "The actual monthly rent appears to differ from this listing."}
    assert client.post("/api/listings/1/reports", json=payload).status_code == 401
    assert client.post("/api/listings/1/reports", headers=headers["student"], json=payload).status_code == 201
    assert client.post("/api/listings/1/reports", headers=headers["student"], json=payload).status_code == 409
    report = client.get("/api/admin/reports", headers=headers["admin"]).json()[0]
    assert client.patch(f"/api/admin/reports/{report['id']}/resolve", headers=headers["admin"]).status_code == 200
    assert client.get("/api/admin/reports", headers=headers["admin"]).json() == []


def test_image_upload_reencodes_and_respects_listing_visibility(client, headers):
    data = BytesIO()
    Image.new("RGB", (30, 30), "green").save(data, "PNG")
    response = client.post("/api/owner/listings/1/photos", headers=headers["owner"], files={"file": ("../../bad.png", data.getvalue(), "image/png")})
    assert response.status_code == 201
    photo_id = response.json()["id"]
    assert client.get(f"/api/photos/{photo_id}").status_code == 404
    private = client.get(f"/api/photos/{photo_id}", headers=headers["owner"])
    assert private.status_code == 200 and private.headers["content-type"] == "image/jpeg"
    client.patch("/api/admin/listings/1", headers=headers["admin"], json={"status": "approved"})
    assert client.get(f"/api/photos/{photo_id}").status_code == 200
    assert client.delete(f"/api/owner/listings/1/photos/{photo_id}", headers=headers["owner"]).status_code == 204
    assert client.get(f"/api/photos/{photo_id}").status_code == 404


def test_invalid_and_oversize_images_rejected(client, headers):
    assert client.post("/api/owner/listings/1/photos", headers=headers["owner"], files={"file": ("image.png", b"not an image", "image/png")}).status_code == 422
    assert (
        client.post(
            "/api/owner/listings/1/photos", headers=headers["owner"], files={"file": ("large.png", b"x" * (5 * 1024 * 1024 + 1), "image/png")}
        ).status_code
        == 413
    )


def test_room_ids_cannot_cross_property_boundaries(client, headers):
    response = client.post(
        "/api/owner/listings/1/availability", headers=headers["owner"], json={"rooms": [{"room_id": 999, "available_beds": 1, "available_from": "2026-01-01"}]}
    )
    assert response.status_code == 422
    with Session(client.app.state.engine) as session:
        room = session.exec(select(Room).where(Room.property_id == 1)).first()
    response = client.post(
        "/api/owner/listings/1/availability",
        headers=headers["owner"],
        json={"rooms": [{"room_id": room.id, "available_beds": room.total_beds + 1, "available_from": "2026-01-01"}]},
    )
    assert response.status_code == 422


def test_admin_campus_and_activity_permissions(client, headers):
    campus = {"name": "Real College", "city": "Delhi", "latitude": 28.6, "longitude": 77.2}
    assert client.post("/api/campuses", headers=headers["owner"], json=campus).status_code == 403
    assert client.post("/api/campuses", headers=headers["admin"], json=campus).status_code == 201
    assert client.post("/api/campuses", headers=headers["admin"], json=campus).status_code == 409
    assert client.get("/api/listings/1/activity", headers=headers["student"]).status_code == 403
    assert client.get("/api/listings/1/activity", headers=headers["owner"]).status_code == 200


def test_hidden_requires_reason_and_cannot_be_saved(client, headers):
    assert client.patch("/api/admin/listings/1", headers=headers["admin"], json={"status": "hidden"}).status_code == 422
    assert client.patch("/api/admin/listings/1", headers=headers["admin"], json={"status": "hidden", "note": "Duplicate property listing"}).status_code == 200
    assert client.put("/api/favourites/1", headers=headers["student"]).status_code == 404
    with Session(client.app.state.engine) as session:
        assert session.get(Property, 1).status == "hidden"


def test_restarting_api_preserves_database(client, headers, listing_payload, tmp_path):
    from fastapi.testclient import TestClient

    from backend.api import create_app

    created = client.post("/api/owner/listings", headers=headers["owner"], json=listing_payload).json()
    second_app = create_app(str(client.app.state.engine.url), tmp_path / "uploads", "a-different-test-secret-at-least-32-characters-long")
    with TestClient(second_app) as second:
        auth = second.post("/api/auth/login", json={"email": "owner@example.com", "password": DEMO_PASSWORD}).json()
        listings = second.get("/api/owner/listings", headers={"Authorization": f"Bearer {auth['access_token']}"}).json()
        assert any(item["id"] == created["id"] for item in listings)


def test_password_whitespace_is_not_silently_changed(client):
    payload = {"name": "Whitespace User", "email": "spaces@example.com", "password": "  spaced-password  ", "role": "student"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/login", json={"email": payload["email"], "password": "spaced-password"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]}).status_code == 200
