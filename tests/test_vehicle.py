"""The simulated vehicle stays inside believable limits."""

import random

import pytest
from config import TEMP_RANGE, VEHICLE_PROFILES
from vehicle import CHARGE_UNTIL, CRUISE_SPEEDS, Vehicle


def test_long_drive_stays_within_limits():
    random.seed(1)
    vehicle = Vehicle("V-0001", 0, redis_client=None)
    battery = vehicle.battery_level
    states = set()
    for _ in range(500):
        vehicle._update_physics(2.0)
        reading = vehicle._get_telemetry()
        states.add(vehicle.drive_state)
        assert 0 <= reading["speed_kmh"] <= CRUISE_SPEEDS[1]
        assert TEMP_RANGE[0] <= reading["motor_temp_c"] <= TEMP_RANGE[1]
        assert 0 <= reading["battery_level"] <= battery
        assert reading["current_a"] >= 0
        battery = reading["battery_level"] + 0.05  # readings are rounded
    assert states == {"accelerate", "cruise", "decelerate", "idle"}


def test_reading_has_every_field_the_ingester_stores():
    reading = Vehicle("V-0001", 1, redis_client=None)._get_telemetry()
    assert {
        "time", "vehicle_id", "battery_level", "motor_temp_c", "speed_kmh", "energy_consumption_kwh",
        "latitude", "longitude", "voltage_v", "current_a", "ambient_temp_c", "tire_pressure_psi",
    } <= set(reading)


@pytest.mark.parametrize("profile", range(len(VEHICLE_PROFILES)))
def test_an_empty_vehicle_stops_and_charges(profile):
    """Vehicles used to reach 0% within minutes, and then kept driving."""
    random.seed(2)
    vehicle = Vehicle("V-0001", profile, redis_client=None)
    lowest, charged = 100.0, False
    for _ in range(20_000):
        before = vehicle.battery_level
        vehicle._update_physics(2.0)
        lowest = min(lowest, vehicle.battery_level)
        if vehicle.battery_level > before:
            assert vehicle.speed == 0, "a vehicle cannot charge while it drives"
            charged = charged or vehicle.battery_level >= CHARGE_UNTIL
    assert lowest > 5
    assert charged


def test_the_battery_lasts_for_a_believable_time():
    random.seed(3)
    vehicle = Vehicle("V-0001", 0, redis_client=None)
    vehicle.battery_level = 90.0
    for _ in range(5 * 60):  # five minutes, and the simulation counts one second for each step
        vehicle._update_physics(2.0)
    assert 60 < vehicle.battery_level < 89


def test_normal_driving_does_not_overheat_the_motor():
    random.seed(4)
    vehicle = Vehicle("V-0001", 0, redis_client=None)
    vehicle.ambient_temp = 40.0
    hottest = 0.0
    for _ in range(5000):
        vehicle._update_physics(2.0)
        hottest = max(hottest, vehicle.motor_temp)
    assert 70 < hottest < 100
