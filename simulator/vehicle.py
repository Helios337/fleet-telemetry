import asyncio
import json
import math
import random
import time as time_module

from config import (
    VehicleConfig, VEHICLE_PROFILES,
    TEMP_RANGE, VOLTAGE_RANGE, AMBIENT_TEMP_RANGE,
    GPS_CENTER_LAT, GPS_CENTER_LNG, GPS_SPREAD,
)


DRIVE_CYCLE_STATES = ["accelerate", "cruise", "decelerate", "idle"]
DRIVE_CYCLE_DURATION = {
    "accelerate": (3, 8),
    "cruise": (5, 20),
    "decelerate": (3, 8),
    "idle": (2, 10),
}
ACCEL_RATE = 15.0   # km/h per second
DECEL_RATE = 20.0   # km/h per second
CRUISE_SPEEDS = (40, 120)

# A motor at 100 km/h settles this many degrees above the air around it.
TEMP_RISE_AT_100_KMH = 45.0
COOLING_PER_SECOND = 0.05

# A real battery lasts for hours. It runs down and charges this many times faster here,
# so that both can be seen during a short demo.
BATTERY_TIME_FACTOR = 10
CHARGE_BELOW = 10.0  # percent
CHARGE_UNTIL = 90.0  # percent
CHARGER_KW = 150.0


class Vehicle:
    def __init__(self, vehicle_id: str, profile_idx: int, redis_client):
        self.vehicle_id = vehicle_id
        profile = VEHICLE_PROFILES[profile_idx % len(VEHICLE_PROFILES)]
        self.config = VehicleConfig(
            vehicle_id=vehicle_id,
            model=profile["model"],
            battery_capacity_kwh=profile["battery_capacity_kwh"],
            base_energy_consumption=profile["base_energy_consumption"],
        )
        self.redis = redis_client

        # State
        self.battery_level = random.uniform(70.0, 100.0)
        self.motor_temp = random.uniform(30.0, 50.0)
        self.speed = 0.0
        self.energy_consumption = 0.0
        self.voltage = VOLTAGE_RANGE[2] + random.uniform(-10, 10)
        self.current = random.uniform(10, 50)
        self.ambient_temp = random.uniform(AMBIENT_TEMP_RANGE[0], AMBIENT_TEMP_RANGE[1])
        self.tire_pressure = random.uniform(40.0, 43.0)

        # GPS: circular route around center
        self.gps_angle = random.uniform(0, 2 * math.pi)
        self.gps_radius = random.uniform(0.002, GPS_SPREAD)
        self._update_gps()

        # Drive cycle
        self.drive_state = "idle"
        self.state_timer = 0
        self.target_speed = 0

        # Anomaly injection
        self.anomaly_cooldown = 0

        # Stats
        self.total_messages = 0

    def _update_gps(self):
        self.gps_angle += random.uniform(-0.1, 0.1)
        self.latitude = GPS_CENTER_LAT + self.gps_radius * math.sin(self.gps_angle)
        self.longitude = GPS_CENTER_LNG + self.gps_radius * math.cos(self.gps_angle)

    def _next_drive_state(self):
        if self.drive_state == "accelerate":
            self.drive_state = "cruise"
        elif self.drive_state == "cruise":
            self.drive_state = "decelerate"
        elif self.drive_state == "decelerate":
            self.drive_state = "idle"
        else:
            self.drive_state = "accelerate"
        min_dur, max_dur = DRIVE_CYCLE_DURATION[self.drive_state]
        self.state_timer = random.randint(min_dur, max_dur)

        if self.drive_state == "accelerate":
            self.target_speed = random.uniform(CRUISE_SPEEDS[0], CRUISE_SPEEDS[1])
        elif self.drive_state == "cruise":
            self.target_speed = self.speed
        else:
            self.target_speed = 0

    def _update_physics(self, dt: float):
        dt = min(dt, 1.0)
        self.state_timer -= dt

        if self.battery_level <= CHARGE_BELOW and self.drive_state != "charging":
            self.drive_state = "charging"
        elif self.drive_state == "charging":
            if self.battery_level >= CHARGE_UNTIL:
                self._next_drive_state()
        elif self.state_timer <= 0:
            self._next_drive_state()

        # Speed
        if self.drive_state == "accelerate":
            self.speed = min(self.speed + ACCEL_RATE * dt, self.target_speed)
        elif self.drive_state == "decelerate":
            self.speed = max(self.speed - DECEL_RATE * dt, 0)
        elif self.drive_state in ("idle", "charging"):
            self.speed = max(self.speed - DECEL_RATE * dt * 2, 0)
        # cruise: maintain speed

        # Battery: energy used on the distance driven, or received from the charger
        hours = dt / 3600.0 * BATTERY_TIME_FACTOR
        used_kwh = self.config.base_energy_consumption * self.speed * hours
        if self.drive_state == "accelerate":
            used_kwh *= 2.5  # acceleration spike
        elif self.drive_state == "decelerate":
            used_kwh *= 0.3  # regen braking
        elif self.drive_state == "charging" and self.speed == 0:
            used_kwh = -CHARGER_KW * hours
        self.battery_level -= 100.0 * used_kwh / self.config.battery_capacity_kwh
        self.battery_level = max(0.0, min(100.0, self.battery_level))

        # Motor temp
        heat_gen = (self.speed / 100.0) * TEMP_RISE_AT_100_KMH * COOLING_PER_SECOND * dt
        heat_cool = max(0, (self.motor_temp - self.ambient_temp) * COOLING_PER_SECOND * dt)
        self.motor_temp += heat_gen - heat_cool
        self.motor_temp += random.gauss(0, 0.5) * dt
        self.motor_temp = max(TEMP_RANGE[0], min(TEMP_RANGE[1], self.motor_temp))

        # Energy consumption
        base_consumption = self.config.base_energy_consumption * (self.speed / 60.0)
        if self.drive_state == "accelerate":
            self.energy_consumption = base_consumption * 3.0 + random.uniform(0, 0.3)
        elif self.drive_state == "decelerate":
            self.energy_consumption = base_consumption * 0.2
        else:
            self.energy_consumption = base_consumption + random.uniform(0, 0.1)

        # Voltage sag at high load
        load_factor = self.speed / 180.0
        self.voltage = VOLTAGE_RANGE[2] - load_factor * 20.0 + random.gauss(0, 2)

        # Current draw
        self.current = (self.energy_consumption / max(self.voltage / 1000, 0.01)) * 10 + random.uniform(-5, 5)
        self.current = max(0, self.current)

        # GPS
        self._update_gps()

        # Tire pressure slow leak
        self.tire_pressure += random.gauss(0, 0.02)

    def _inject_anomaly(self):
        """Inject a random anomaly. Returns (alert_type, severity, value, threshold, message) or None."""
        if self.anomaly_cooldown > 0:
            self.anomaly_cooldown -= 1
            return None

        roll = random.random()
        if roll < 0.005:  # 0.5% chance per tick
            self.anomaly_cooldown = random.randint(30, 120)
            anomaly_type = random.choice(["motor_overheat", "voltage_drop", "energy_spike"])

            if anomaly_type == "motor_overheat":
                self.motor_temp = random.uniform(105.0, 118.0)
                return ("motor_overheat", "critical", self.motor_temp, 100.0,
                        f"Motor overheat on {self.vehicle_id}: {self.motor_temp:.1f}°C")
            elif anomaly_type == "voltage_drop":
                self.voltage = random.uniform(240.0, 270.0)
                return ("battery_voltage_drop", "warning", self.voltage, 300.0,
                        f"Voltage drop on {self.vehicle_id}: {self.voltage:.1f} V")
            elif anomaly_type == "energy_spike":
                self.energy_consumption = random.uniform(2.5, 3.5)
                return ("energy_spike", "info", self.energy_consumption, 2.0,
                        f"Energy spike on {self.vehicle_id}: {self.energy_consumption:.2f} kWh")
        return None

    def _get_telemetry(self) -> dict:
        return {
            "time": time_module.strftime("%Y-%m-%dT%H:%M:%SZ", time_module.gmtime()),
            "vehicle_id": self.vehicle_id,
            "model": self.config.model,
            "battery_level": round(self.battery_level, 1),
            "motor_temp_c": round(self.motor_temp, 1),
            "speed_kmh": round(self.speed, 1),
            "energy_consumption_kwh": round(self.energy_consumption, 3),
            "latitude": round(self.latitude, 6),
            "longitude": round(self.longitude, 6),
            "voltage_v": round(self.voltage, 1),
            "current_a": round(self.current, 1),
            "ambient_temp_c": round(self.ambient_temp, 1),
            "tire_pressure_psi": round(self.tire_pressure, 1),
        }

    async def run(self):
        print(f"  {self.vehicle_id} ({self.config.model}) started")
        while True:
            dt = 2.0  # fixed 2s tick
            await asyncio.sleep(dt)

            self._update_physics(dt)

            telemetry = self._get_telemetry()

            # Publish to Redis
            await self.redis.publish("telemetry:raw", json.dumps(telemetry))

            # Check anomaly injection
            anomaly = self._inject_anomaly()
            if anomaly:
                alert = {
                    "time": telemetry["time"],
                    "vehicle_id": self.vehicle_id,
                    "alert_type": anomaly[0],
                    "severity": anomaly[1],
                    "value": anomaly[2],
                    "threshold": anomaly[3],
                    "message": anomaly[4],
                }
                await self.redis.publish("alerts:raw", json.dumps(alert))

            self.total_messages += 1