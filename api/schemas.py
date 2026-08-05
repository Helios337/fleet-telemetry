from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class VehicleResponse(BaseModel):
    vehicle_id: str
    model: Optional[str] = None
    battery_capacity_kwh: Optional[float] = None
    firmware_version: Optional[str] = None
    battery_level: Optional[float] = None
    motor_temp_c: Optional[float] = None
    speed_kmh: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    last_seen: Optional[datetime] = None


class TelemetryPoint(BaseModel):
    time: datetime
    battery_level: Optional[float] = None
    motor_temp_c: Optional[float] = None
    speed_kmh: Optional[float] = None
    energy_consumption_kwh: Optional[float] = None
    voltage_v: Optional[float] = None
    current_a: Optional[float] = None


class AlertResponse(BaseModel):
    id: int
    time: datetime
    vehicle_id: str
    alert_type: str
    severity: str
    value: Optional[float] = None
    threshold: Optional[float] = None
    message: Optional[str] = None


class FleetStats(BaseModel):
    total_vehicles: int
    active_vehicles: int
    avg_battery_level: float
    total_alerts: int
    messages_per_sec: float


class WSMessage(BaseModel):
    type: str  # "telemetry" | "alert" | "snapshot"
    data: dict