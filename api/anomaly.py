import asyncio
import json
import os
from collections import defaultdict
from typing import Optional

import numpy as np
import redis.asyncio as aioredis

import db


REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")

# Rolling windows per vehicle per metric: vehicle_id -> {metric: [values]}
_windows: dict = defaultdict(lambda: defaultdict(list))
WINDOW_SIZE = 20
ZSCORE_THRESHOLD = 3.0

# Severity thresholds
CRITICAL_TEMP = 100.0
WARNING_VOLTAGE = 300.0
INFO_ENERGY = 2.0

ALERT_TEXT = {
    "motor_overheat": "Motor overheat on {}: {:.1f}°C",
    "battery_voltage_drop": "Voltage drop on {}: {:.1f} V",
    "energy_spike": "Energy spike on {}: {:.2f} kWh",
    "current_surge": "Current surge on {}: {:.0f} A",
}

_redis = None
_broadcast_callback = None


async def connect_redis():
    global _redis
    if _redis is None:
        _redis = await aioredis.from_url(
            f"redis://{REDIS_HOST}:6379",
            max_connections=5,
            decode_responses=True,
        )
    return _redis


def set_broadcast_callback(cb):
    global _broadcast_callback
    _broadcast_callback = cb


async def _broadcast(alert: dict):
    if _broadcast_callback:
        await _broadcast_callback(alert)


def _rolling_zscore(vehicle_id: str, metric: str, value: float) -> Optional[dict]:
    window = _windows[vehicle_id][metric]
    window.append(value)

    # Keep only last N
    if len(window) > WINDOW_SIZE:
        window.pop(0)

    if len(window) < 10:  # need minimum samples
        return None

    mean = np.mean(window)
    std = np.std(window)
    if std < 1e-6:
        return None

    z = (value - mean) / std
    # Only a change for the worse is an alert. A hot motor that cools down quickly is good news.
    worse = -z if metric == "voltage_v" else z
    if worse > ZSCORE_THRESHOLD:
        alert_type = None
        severity = None
        threshold = None

        if metric == "motor_temp_c" and value > CRITICAL_TEMP:
            alert_type = "motor_overheat"
            severity = "critical"
            threshold = CRITICAL_TEMP
        elif metric == "voltage_v" and value < WARNING_VOLTAGE:
            alert_type = "battery_voltage_drop"
            severity = "warning"
            threshold = WARNING_VOLTAGE
        elif metric == "energy_consumption_kwh" and value > INFO_ENERGY:
            alert_type = "energy_spike"
            severity = "info"
            threshold = INFO_ENERGY
        elif metric == "current_a" and value > 300:
            alert_type = "current_surge"
            severity = "warning"
            threshold = 300.0

        if alert_type:
            return {
                "vehicle_id": vehicle_id,
                "alert_type": alert_type,
                "severity": severity,
                "value": round(float(value), 2),
                "threshold": threshold,
                "message": f"{ALERT_TEXT[alert_type].format(vehicle_id, value)} (z={z:.1f})",
            }
    return None


async def analyze_telemetry(telemetry: dict):
    """Analyze a telemetry reading for anomalies."""
    vehicle_id = telemetry["vehicle_id"]
    metrics = ["motor_temp_c", "voltage_v", "energy_consumption_kwh", "current_a"]

    for metric in metrics:
        if metric in telemetry and telemetry[metric] is not None:
            result = _rolling_zscore(vehicle_id, metric, telemetry[metric])
            if result:
                alert = {
                    "time": telemetry.get("time", ""),
                    **result,
                }
                # Store to DB
                try:
                    await db.insert_alert(alert)
                except Exception as e:
                    print(f"[ANOMALY] DB insert error: {e}")

                # Broadcast via WebSocket
                await _broadcast(alert)


async def anomaly_listener():
    """Listen to telemetry:raw Redis channel and run anomaly detection."""
    r = await connect_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe("telemetry:raw")

    print("[ANOMALY] Listener started on telemetry:raw")

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                data = json.loads(message["data"])
                await analyze_telemetry(data)
            except json.JSONDecodeError:
                pass
    except asyncio.CancelledError:
        pass
    finally:
        await pubsub.unsubscribe("telemetry:raw")


async def shutdown():
    global _redis
    if _redis:
        await _redis.close()
        _redis = None