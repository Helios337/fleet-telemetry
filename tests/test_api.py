"""API routes and the live stream, with the database replaced by a stand-in."""

import asyncio
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

import main

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
client = TestClient(main.app)


@pytest.fixture
def database(monkeypatch):
    asked = {}

    async def telemetry(vehicle_id, hours):
        asked.update(vehicle_id=vehicle_id, hours=hours)
        return [{"time": NOW, "battery_level": 80.0}]

    async def latest(vehicle_id):
        return {"time": NOW, "battery_level": 80.0} if vehicle_id == "V-0001" else None

    async def alerts(_vehicle_id, limit=20):
        return []

    monkeypatch.setattr(main.db, "get_vehicle_telemetry", telemetry)
    monkeypatch.setattr(main.db, "get_latest_telemetry", latest)
    monkeypatch.setattr(main.db, "get_vehicle_alerts", alerts)
    return asked


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_telemetry_range_is_a_number_of_hours(database):
    assert client.get("/api/vehicles/V-0001/telemetry?range=6").status_code == 200
    assert database == {"vehicle_id": "V-0001", "hours": 6}
    assert client.get("/api/vehicles/V-0001/telemetry?range=1h").status_code == 422


def test_vehicle_detail(database):
    answer = client.get("/api/vehicles/V-0001")
    assert answer.status_code == 200 and answer.json()["latest"]["battery_level"] == 80.0


def test_unknown_vehicle_is_not_found(database):
    assert client.get("/api/vehicles/V-9999").status_code == 404


def test_live_message_reaches_open_dashboards_and_drops_closed_ones(monkeypatch):
    class Dashboard:
        def __init__(self, is_open):
            self.is_open, self.received = is_open, []

        async def send_json(self, message):
            if not self.is_open:
                raise RuntimeError("closed")
            self.received.append(message)

    connected, closed = Dashboard(True), Dashboard(False)
    monkeypatch.setattr(main, "_ws_connections", {connected, closed})
    message = {"type": "telemetry", "data": {"vehicle_id": "V-0001"}}
    asyncio.run(main.broadcast_ws(message))
    assert connected.received == [message]
    assert main._ws_connections == {connected}
