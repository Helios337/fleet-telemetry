import os
from datetime import datetime

import asyncpg


DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", 5432))
DB_NAME = os.environ.get("DB_NAME", "fleet")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "fleetpass")

_pool = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            min_size=2,
            max_size=10,
        )
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


async def get_vehicles():
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT DISTINCT ON (v.vehicle_id)
                v.vehicle_id,
                v.model,
                v.battery_capacity_kwh,
                v.firmware_version,
                t.battery_level,
                t.motor_temp_c,
                t.speed_kmh,
                t.latitude,
                t.longitude,
                t.time as last_seen
            FROM vehicles v
            LEFT JOIN telemetry t ON v.vehicle_id = t.vehicle_id
            ORDER BY v.vehicle_id, t.time DESC
            """
        )
        return [dict(r) for r in rows]


async def get_vehicle_telemetry(vehicle_id: str, range_hours: int = 1):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT time, battery_level, motor_temp_c, speed_kmh,
                   energy_consumption_kwh, voltage_v, current_a
            FROM telemetry
            WHERE vehicle_id = $1
              AND time > NOW() - ($2 || ' hours')::INTERVAL
            ORDER BY time DESC
            LIMIT 500
            """,
            vehicle_id, str(range_hours),
        )
        return [dict(r) for r in rows]


async def get_latest_telemetry(vehicle_id: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT time, battery_level, motor_temp_c, speed_kmh,
                   energy_consumption_kwh, voltage_v, current_a,
                   latitude, longitude, ambient_temp_c, tire_pressure_psi
            FROM telemetry
            WHERE vehicle_id = $1
            ORDER BY time DESC
            LIMIT 1
            """,
            vehicle_id,
        )
        return dict(row) if row else None


async def get_vehicle_alerts(vehicle_id: str, limit: int = 20):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, time, vehicle_id, alert_type, severity, value, threshold, message
            FROM alerts
            WHERE vehicle_id = $1
            ORDER BY time DESC
            LIMIT $2
            """,
            vehicle_id, limit,
        )
        return [dict(r) for r in rows]


async def get_all_alerts(limit: int = 50):
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT id, time, vehicle_id, alert_type, severity, value, threshold, message
            FROM alerts
            ORDER BY time DESC
            LIMIT $1
            """,
            limit,
        )
        return [dict(r) for r in rows]


async def insert_alert(alert: dict):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO alerts (time, vehicle_id, alert_type, severity, value, threshold, message)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            """,
            datetime.fromisoformat(alert["time"]), alert["vehicle_id"], alert["alert_type"],
            alert["severity"], alert["value"], alert["threshold"], alert["message"],
        )


async def get_fleet_stats():
    pool = await get_pool()
    async with pool.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM vehicles")
        active = await conn.fetchval(
            """
            SELECT COUNT(DISTINCT vehicle_id) FROM telemetry
            WHERE time > NOW() - INTERVAL '10 seconds'
            """
        )
        avg_battery = await conn.fetchval(
            """
            SELECT AVG(battery_level) FROM (
                SELECT DISTINCT ON (vehicle_id) battery_level
                FROM telemetry
                ORDER BY vehicle_id, time DESC
            ) sub
            """
        ) or 0.0
        alerts_count = await conn.fetchval(
            "SELECT COUNT(*) FROM alerts WHERE time > NOW() - INTERVAL '1 hour'"
        ) or 0
        msg_count = await conn.fetchval(
            "SELECT COUNT(*) FROM telemetry WHERE time > NOW() - INTERVAL '1 minute'"
        ) or 0

        return {
            "total_vehicles": total,
            "active_vehicles": active,
            "avg_battery_level": round(float(avg_battery), 1),
            "total_alerts": alerts_count,
            "messages_per_sec": round(msg_count / 60.0, 1),
        }
