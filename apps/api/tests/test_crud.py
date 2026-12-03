from concurrent.futures import ThreadPoolExecutor
from os import getenv
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import app

TEST_DATABASE_URL = getenv("TRIPPLANNER_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="Set TRIPPLANNER_TEST_DATABASE_URL to a disposable, migrated PostgreSQL database",
)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    with TestClient(app) as client:
        yield client


def assert_problem(response, status, code):
    assert response.status_code == status, response.text
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["status"] == status
    assert body["type"] == f"urn:tripplanner:problem:{code}"
    return body


def create_trip(client):
    response = client.post(
        "/trips", json={"name": "大阪", "startDate": "2027-01-01", "endDate": "2027-01-03"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_place_crud_and_source_deduplication(client):
    city = f"大阪-{uuid4()}"
    payload = {
        "city": city,
        "district": "南・難波",
        "name": "景點",
        "lat": 34.66,
        "lon": 135.50,
        "suggestedStayMinutes": 60,
        "openingHours": {"allDay": True, "open": None, "close": None},
        "source": "test",
        "sourceId": city,
    }
    response = client.post("/places", json=payload)
    assert response.status_code == 201, response.text
    place = response.json()
    assert place["priority"] == 2
    assert place["openingHours"] == payload["openingHours"]
    assert_problem(client.post("/places", json=payload), 409, "duplicate_place_source")

    path = f"/places/{place['id']}"
    assert client.get(path).json() == place
    assert_problem(client.patch(path, json={"archived": None}), 422, "invalid_request")
    assert_problem(client.patch(path, json={"lat": 91}), 422, "invalid_request")

    response = client.patch(path, json={"archived": True, "priority": 1})
    assert response.status_code == 200
    assert response.json()["priority"] == 1
    assert client.get("/places", params={"city": city}).json() == []
    filters = {"city": city, "district": payload["district"], "includeArchived": True}
    assert client.get("/places", params=filters).json() == [response.json()]
    assert client.delete(path).status_code == 204
    assert_problem(client.get(path), 404, "place_not_found")


def test_trip_dates_and_places_in_use_are_preserved(client):
    trip = create_trip(client)
    assert trip["version"] == 1 and trip["pace"] == "medium"
    assert [day["date"] for day in trip["days"]] == ["2027-01-01", "2027-01-02", "2027-01-03"]
    assert trip["days"][0]["startTime"] == "09:00:00"
    assert all(day["items"] == [] for day in trip["days"])

    place = client.post(
        "/places", json={"city": "大阪", "name": "景點", "suggestedStayMinutes": 60}
    ).json()
    with psycopg.connect(TEST_DATABASE_URL) as db:
        db.execute(
            """INSERT INTO day_item (trip_id, day_id, place_id, seq, planned_start, locked)
               VALUES (%s, %s, %s, 0, '10:00', true)""",
            (trip["id"], trip["days"][1]["id"], place["id"]),
        )

    trip_path = f"/trips/{trip['id']}"
    place_path = f"/places/{place['id']}"
    assert_problem(client.delete(place_path), 409, "place_in_use")
    item = client.get(trip_path).json()["days"][1]["items"][0]
    assert item["place"] == {"id": place["id"], "city": "大阪", "name": "景點"}
    assert item["plannedStart"] == "10:00:00" and item["locked"] is True
    assert "plannedEnd" not in item

    response = client.patch(trip_path, json={"version": 1, "startDate": "2027-01-03"})
    assert_problem(response, 422, "trip_days_in_use")
    assert client.get(trip_path).json()["version"] == 1
    assert_problem(
        client.patch(trip_path, json={"version": 1, "startDate": "2027-01-04"}),
        422,
        "invalid_trip_dates",
    )

    response = client.patch(
        trip_path, json={"version": 1, "startDate": "2027-01-02", "endDate": "2027-01-04"}
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["version"] == 2
    assert [d["date"] for d in updated["days"]] == ["2027-01-02", "2027-01-03", "2027-01-04"]
    assert updated["days"][0]["id"] == trip["days"][1]["id"]
    assert updated["days"][0]["items"] == [item]
    assert updated in client.get("/trips").json()
    conflict = assert_problem(
        client.delete(trip_path, params={"version": 1}), 409, "version_conflict"
    )
    assert conflict["currentVersion"] == 2
    assert client.delete(trip_path, params={"version": 2}).status_code == 204
    assert_problem(client.get(trip_path), 404, "trip_not_found")
    assert client.delete(place_path).status_code == 204


def test_concurrent_trip_edits_cannot_overwrite_each_other(client):
    trip = create_trip(client)
    path = f"/trips/{trip['id']}"

    def patch(name):
        return client.patch(path, json={"version": 1, "name": name})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = sorted(pool.map(patch, ["京都", "東京"]), key=lambda r: r.status_code)

    success, conflict = responses
    assert success.status_code == 200, success.text
    assert success.json()["version"] == 2
    assert assert_problem(conflict, 409, "version_conflict")["currentVersion"] == 2
    assert client.get(path).json() == success.json()
    assert client.delete(path, params={"version": 2}).status_code == 204
