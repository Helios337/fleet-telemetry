import numpy as np
from dataclasses import dataclass
from typing import Tuple


@dataclass
class VehicleConfig:
    vehicle_id: str
    model: str
    battery_capacity_kwh: float
    base_energy_consumption: float  # kWh per km at cruise


VEHICLE_PROFILES = [
    {
        "model": "Model Y",
        "battery_capacity_kwh": 75.0,
        "base_energy_consumption": 0.15,
    },
    {
        "model": "Cybertruck",
        "battery_capacity_kwh": 123.0,
        "base_energy_consumption": 0.35,
    },
    {
        "model": "Model S Plaid",
        "battery_capacity_kwh": 100.0,
        "base_energy_consumption": 0.22,
    },
]


# Telemetry parameter ranges: (min, max, nominal)
TEMP_RANGE: Tuple[float, float, float] = (20.0, 120.0, 55.0)
SPEED_RANGE: Tuple[float, float] = (0.0, 180.0)
ENERGY_RANGE: Tuple[float, float] = (0.0, 3.5)
VOLTAGE_RANGE: Tuple[float, float, float] = (250.0, 400.0, 375.0)
CURRENT_RANGE: Tuple[float, float] = (0.0, 350.0)
AMBIENT_TEMP_RANGE: Tuple[float, float] = (15.0, 40.0)
TIRE_PRESSURE_RANGE: Tuple[float, float] = (38.0, 45.0)

# GPS center for simulated driving (NIT Rourkela area)
GPS_CENTER_LAT = 22.2563
GPS_CENTER_LNG = 84.8491
GPS_SPREAD = 0.015  # ~1.5km radius