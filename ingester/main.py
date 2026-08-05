import asyncio
import json
import os
import time
from datetime import datetime

import asyncpg
import redis.asyncio as aioredis


REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", 5432))
DB_NAME = os.environ.get("DB_NAME", "fleet")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "fleetpass")
BATCH_SIZE = int(os.environ.get("BATCH_SIZE", 100))
BATCH_TIMEOUT = int(os.environ.get("BATCH_TIMEOUT", 5))


def _parse_ts(ts: str):
    """Parse ISO timestamp string to datetime."""
    return datetime.strptime(ts.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")


class Ingester:
    def __init__(self):
        self.redis = None
        self.pg = None
        self.running = True
        self.telemetry_buffer = []
        self.alert_buffer = []
        self.total_received = 0
        self.total_inserted = 0
        self.total_alerts = 0
        self.max_buffer = BATCH_SIZE
        self.flush_interval = BATCH_TIMEOUT
        self.last_flush = time.time()
        self.stats_interval = 30
        self.last_stats = time.time()

    async def connect_redis(self):
        self.redis = await aioredis.from_url(
            f"redis://{REDIS_HOST}:6379",
            max_connections=5,
            decode_responses=True,
        )
        pong = await self.redis.ping()
        print(f"[INGEST] Redis connected: {pong}")

    async def connect_db(self):
        self.pg = await asyncpg.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
        )
        print("[INGEST] TimescaleDB connected")

    async def flush_telemetry(self):
        if not self.telemetry_buffer:
            return

        batch = self.telemetry_buffer[:]
        self.telemetry_buffer.clear()
        self.last_flush = time.time()

        try:
            await self.pg.executemany(
                """
                INSERT INTO telemetry (time, vehicle_id, battery_level, motor_temp_c,
                    speed_kmh, energy_consumption_kwh, latitude, longitude,
                    voltage_v, current_a, ambient_temp_c, tire_pressure_psi)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                ON CONFLICT DO NOTHING
                """,
                [
                    (
                        _parse_ts(row["time"]),
                        row["vehicle_id"],
                        row["battery_level"],
                        row["motor_temp_c"],
                        row["speed_kmh"],
                        row["energy_consumption_kwh"],
                        row["latitude"],
                        row["longitude"],
                        row["voltage_v"],
                        row["current_a"],
                        row["ambient_temp_c"],
                        row["tire_pressure_psi"],
                    )
                    for row in batch
                ],
            )
            self.total_inserted += len(batch)
        except Exception as e:
            print(f"[INGEST] Telemetry insert error: {e}")
            # Re-queue
            self.telemetry_buffer.extend(batch)

    async def flush_alerts(self):
        if not self.alert_buffer:
            return

        batch = self.alert_buffer[:]
        self.alert_buffer.clear()

        try:
            await self.pg.executemany(
                """
                INSERT INTO alerts (time, vehicle_id, alert_type, severity, value, threshold, message)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                [
                    (
                        _parse_ts(row["time"]),
                        row["vehicle_id"],
                        row["alert_type"],
                        row["severity"],
                        row["value"],
                        row["threshold"],
                        row["message"],
                    )
                    for row in batch
                ],
            )
            self.total_alerts += len(batch)
        except Exception as e:
            print(f"[INGEST] Alert insert error: {e}")
            self.alert_buffer.extend(batch)

    async def process_telemetry(self, message):
        try:
            data = json.loads(message)
            self.telemetry_buffer.append(data)
            self.total_received += 1

            if len(self.telemetry_buffer) >= self.max_buffer:
                await self.flush_telemetry()
        except json.JSONDecodeError:
            pass

    async def process_alert(self, message):
        try:
            data = json.loads(message)
            self.alert_buffer.append(data)
            if len(self.alert_buffer) >= 20:
                await self.flush_alerts()
        except json.JSONDecodeError:
            pass

    async def periodic_flush(self):
        while self.running:
            await asyncio.sleep(1)

            now = time.time()
            # Flush by timeout
            if self.telemetry_buffer and (now - self.last_flush) >= self.flush_interval:
                await self.flush_telemetry()
            if self.alert_buffer and (now - self.last_flush) >= 2:
                await self.flush_alerts()

            # Stats
            if (now - self.last_stats) >= self.stats_interval:
                elapsed = now - self.last_stats
                rate = self.total_received / elapsed
                print(
                    f"[INGEST] STATS | received={self.total_received} | "
                    f"inserted={self.total_inserted} | "
                    f"alerts={self.total_alerts} | "
                    f"buffer={len(self.telemetry_buffer)}"
                )
                self.last_stats = now

    async def run(self):
        await self.connect_db()
        await self.connect_redis()

        # Periodic flush task
        flush_task = asyncio.create_task(self.periodic_flush())

        pubsub = self.redis.pubsub()
        await pubsub.subscribe("telemetry:raw", "alerts:raw")

        print("[INGEST] Subscribed to telemetry:raw and alerts:raw")

        try:
            async for message in pubsub.listen():
                if not self.running:
                    break
                if message["type"] != "message":
                    continue

                channel = message["channel"]
                if channel == "telemetry:raw":
                    await self.process_telemetry(message["data"])
                elif channel == "alerts:raw":
                    await self.process_alert(message["data"])
        except asyncio.CancelledError:
            pass
        finally:
            flush_task.cancel()
            await self.shutdown()

    async def shutdown(self):
        self.running = False
        # Final flush
        await self.flush_telemetry()
        await self.flush_alerts()
        if self.redis:
            await self.redis.close()
        if self.pg:
            await self.pg.close()
        print("[INGEST] Shutdown complete")


async def main():
    ingester = Ingester()
    try:
        await ingester.run()
    except asyncio.CancelledError:
        await ingester.shutdown()


if __name__ == "__main__":
    asyncio.run(main())