import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import List

import redis.asyncio as aioredis
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware

import db
from schemas import VehicleResponse, TelemetryPoint, AlertResponse, FleetStats

# Global Redis for telemetry relay
_redis = None
_ws_connections = set()
_ws_lock = asyncio.Lock()

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")


async def connect_redis():
    global _redis
    if _redis is None:
        _redis = await aioredis.from_url(
            f"redis://{REDIS_HOST}:6379",
            max_connections=5,
            decode_responses=True,
        )
    return _redis


async def broadcast_ws(message: dict):
    """Broadcast a message to all connected WebSocket clients."""
    if not _ws_connections:
        return
    async with _ws_lock:
        stale = set()
        for ws in _ws_connections:
            try:
                await ws.send_json(message)
            except Exception:
                stale.add(ws)
        _ws_connections.difference_update(stale)


async def redis_telemetry_relay():
    """Relay telemetry from Redis to WebSocket clients."""
    r = await connect_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe("telemetry:raw", "alerts:raw")

    print("[API] Redis relay started")

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                data = json.loads(message["data"])
                channel = message["channel"]
                if channel == "telemetry:raw":
                    await broadcast_ws({"type": "telemetry", "data": data})
                elif channel == "alerts:raw":
                    await broadcast_ws({"type": "alert", "data": data})
            except json.JSONDecodeError:
                pass
    except asyncio.CancelledError:
        pass
    finally:
        await pubsub.unsubscribe("telemetry:raw", "alerts:raw")


async def anomaly_broadcast_callback(alert: dict):
    """Callback from anomaly detector to push alerts to WS."""
    await broadcast_ws({"type": "alert", "data": alert})


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await db.get_pool()  # init pool
    await connect_redis()
    import anomaly
    anomaly.set_broadcast_callback(anomaly_broadcast_callback)

    # Start background tasks
    relay_task = asyncio.create_task(redis_telemetry_relay())
    anomaly_task = asyncio.create_task(anomaly.anomaly_listener())

    yield

    # Shutdown
    relay_task.cancel()
    anomaly_task.cancel()
    await db.close_pool()
    await anomaly.shutdown()
    global _redis
    if _redis:
        await _redis.close()


app = FastAPI(title="Fleet Telemetry API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/api/vehicles", response_model=List[VehicleResponse])
async def list_vehicles():
    rows = await db.get_vehicles()
    # Map dict keys to match schema
    result = []
    for r in rows:
        result.append(VehicleResponse(
            vehicle_id=r["vehicle_id"],
            model=r.get("model"),
            battery_capacity_kwh=r.get("battery_capacity_kwh"),
            firmware_version=r.get("firmware_version"),
            battery_level=r.get("battery_level"),
            motor_temp_c=r.get("motor_temp_c"),
            speed_kmh=r.get("speed_kmh"),
            latitude=r.get("latitude"),
            longitude=r.get("longitude"),
            last_seen=r.get("last_seen"),
        ))
    return result


@app.get("/api/vehicles/{vehicle_id}/telemetry", response_model=List[TelemetryPoint])
async def vehicle_telemetry(vehicle_id: str, range_h: int = Query(1, alias="range")):
    rows = await db.get_vehicle_telemetry(vehicle_id, range_h)
    return [TelemetryPoint(**r) for r in rows]


@app.get("/api/vehicles/{vehicle_id}/alerts", response_model=List[AlertResponse])
async def vehicle_alerts(vehicle_id: str):
    rows = await db.get_vehicle_alerts(vehicle_id)
    return [AlertResponse(**r) for r in rows]


@app.get("/api/alerts", response_model=List[AlertResponse])
async def all_alerts(limit: int = Query(50, le=200)):
    rows = await db.get_all_alerts(limit)
    return [AlertResponse(**r) for r in rows]


@app.get("/api/stats", response_model=FleetStats)
async def fleet_stats():
    return await db.get_fleet_stats()


@app.get("/api/vehicles/{vehicle_id}")
async def vehicle_detail(vehicle_id: str):
    latest = await db.get_latest_telemetry(vehicle_id)
    if not latest:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    alerts = await db.get_vehicle_alerts(vehicle_id, limit=10)
    return {
        "vehicle_id": vehicle_id,
        "latest": {k: v for k, v in latest.items() if not isinstance(v, datetime) or str(v)} | {"time": str(latest["time"])},
        "alerts": alerts,
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    async with _ws_lock:
        _ws_connections.add(websocket)

    # Send snapshot of current fleet state
    try:
        vehicles = await db.get_vehicles()
        # Clean datetime serialization
        clean_vehicles = []
        for v in vehicles:
            cv = {k: (str(v) if isinstance(v, datetime) else v) for k, v in v.items()}
            clean_vehicles.append(cv)
        await websocket.send_json({"type": "snapshot", "data": {"vehicles": clean_vehicles}})
    except Exception as e:
        print(f"[WS] Snapshot error: {e}")

    try:
        while True:
            # Keep alive - wait for ping/close
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        async with _ws_lock:
            _ws_connections.discard(websocket)
