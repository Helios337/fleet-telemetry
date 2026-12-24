"""The rolling z-score detector."""

import asyncio
from datetime import datetime, timezone

import anomaly
import pytest

STEADY = {"motor_temp_c": 55.0, "voltage_v": 370.0, "energy_consumption_kwh": 0.3, "current_a": 40.0}


@pytest.fixture
def detected(monkeypatch):
    """Alerts the detector saves and sends, without a database or Redis."""
    saved, sent = [], []

    async def save(alert):
        saved.append(alert)

    async def send(alert):
        sent.append(alert)

    anomaly._windows.clear()
    monkeypatch.setattr(anomaly.db, "insert_alert", save)
    monkeypatch.setattr(anomaly, "_broadcast_callback", send)
    return saved, sent


def feed(readings):
    async def run():
        for i, reading in enumerate(readings):
            # Small changes, because real sensors never repeat one exact value.
            steady = {name: value + (i % 3) * 0.1 for name, value in STEADY.items()}
            await anomaly.analyze_telemetry(
                {"vehicle_id": "V-0001", "time": "2026-01-01T00:00:00Z", **steady, **reading}
            )

    asyncio.run(run())


@pytest.mark.parametrize(
    "reading,alert_type,severity",
    [
        ({"motor_temp_c": 112.0}, "motor_overheat", "critical"),
        ({"voltage_v": 250.0}, "battery_voltage_drop", "warning"),
        ({"energy_consumption_kwh": 3.0}, "energy_spike", "info"),
        ({"current_a": 340.0}, "current_surge", "warning"),
    ],
)
def test_sudden_jump_raises_one_alert(detected, reading, alert_type, severity):
    feed([{}] * 25 + [reading])
    saved, sent = detected
    assert [(a["alert_type"], a["severity"]) for a in saved] == [(alert_type, severity)]
    assert sent == saved


def test_steady_driving_and_harmless_jumps_raise_nothing(detected):
    feed([{}] * 40 + [{"motor_temp_c": 80.0}])
    assert detected == ([], [])


@pytest.mark.parametrize(
    "bad,better", [({"motor_temp_c": 119.0}, {"motor_temp_c": 104.0}), ({"voltage_v": 250.0}, {"voltage_v": 290.0})]
)
def test_getting_better_raises_nothing(detected, bad, better):
    """A motor that cooled from 119 to 104 degrees used to be reported as overheating."""
    feed([bad] * 25)
    saved, _ = detected
    saved.clear()
    feed([better])
    assert saved == []


def test_alert_message_can_be_read_by_a_person(detected):
    feed([{}] * 25 + [{"motor_temp_c": 112.0}])
    assert detected[0][0]["message"].startswith("Motor overheat on V-0001: 112.0°C (z=")


def test_too_few_readings_raise_nothing(detected):
    feed([{}] * 5 + [{"motor_temp_c": 115.0}])
    assert detected == ([], [])


def test_alert_time_reaches_the_database_as_a_date(monkeypatch):
    """asyncpg refuses text for a timestamp column, so alerts used to be lost."""
    written = []

    class Connection:
        async def execute(self, _query, *values):
            written.append(values)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return False

    class Pool:
        def acquire(self):
            return Connection()

    async def pool():
        return Pool()

    monkeypatch.setattr(anomaly.db, "get_pool", pool)
    asyncio.run(
        anomaly.db.insert_alert(
            {
                "time": "2026-01-01T00:00:00Z", "vehicle_id": "V-0001", "alert_type": "motor_overheat",
                "severity": "critical", "value": 112.0, "threshold": 100.0, "message": "hot",
            }
        )
    )
    assert written[0][0] == datetime(2026, 1, 1, tzinfo=timezone.utc)
