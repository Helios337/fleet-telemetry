import asyncio
import os
import signal
import time

import asyncpg
import redis.asyncio as aioredis

from vehicle import Vehicle


REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
DB_HOST = os.environ.get("DB_HOST", "localhost")
DB_PORT = int(os.environ.get("DB_PORT", 5432))
DB_NAME = os.environ.get("DB_NAME", "fleet")
DB_USER = os.environ.get("DB_USER", "postgres")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "fleetpass")
FLEET_SIZE = int(os.environ.get("FLEET_SIZE", 50))


class FleetManager:
    def __init__(self):
        self.redis = None
        self.pg = None
        self.vehicles = []
        self.vehicle_tasks = []
        self.running = True
        self.start_time = time.time()

    async def connect_redis(self):
        self.redis = await aioredis.from_url(
            f"redis://{REDIS_HOST}:6379",
            max_connections=100,
            decode_responses=True,
        )
        pong = await self.redis.ping()
        print(f"[SIM] Redis connected: {pong}")

    async def connect_db(self):
        self.pg = await asyncpg.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
        )
        print("[SIM] TimescaleDB connected")

    async def register_vehicles(self):
        profile_count = 3
        for i in range(FLEET_SIZE):
            vid = f"V-{i + 1:04d}"
            profile_idx = i % profile_count
            profile = [
                {"model": "Model Y", "battery_capacity_kwh": 75.0},
                {"model": "Cybertruck", "battery_capacity_kwh": 123.0},
                {"model": "Model S Plaid", "battery_capacity_kwh": 100.0},
            ][profile_idx]

            await self.pg.execute(
                """
                INSERT INTO vehicles (vehicle_id, model, battery_capacity_kwh, firmware_version)
                VALUES ($1, $2, $3, 'v12.5')
                ON CONFLICT (vehicle_id) DO NOTHING
                """,
                vid, profile["model"], profile["battery_capacity_kwh"],
            )

    async def spawn_vehicles(self):
        for i in range(FLEET_SIZE):
            vid = f"V-{i + 1:04d}"
            profile_idx = i % 3
            vehicle = Vehicle(vid, profile_idx, self.redis)
            self.vehicles.append(vehicle)
            self.vehicle_tasks.append(asyncio.create_task(vehicle.run()))

        print(f"[SIM] Spawned {FLEET_SIZE} vehicles")

    async def stats_reporter(self):
        while self.running:
            await asyncio.sleep(30)
            elapsed = time.time() - self.start_time
            total_messages = sum(vehicle.total_messages for vehicle in self.vehicles)
            msg_per_sec = total_messages / elapsed if elapsed > 0 else 0
            print(
                f"[SIM] STATS | elapsed={elapsed:.0f}s | "
                f"vehicles={FLEET_SIZE} | "
                f"total_msgs={total_messages} | "
                f"msg/s={msg_per_sec:.1f}"
            )

    async def shutdown(self):
        self.running = False
        print("\n[SIM] Shutting down...")
        for task in self.vehicle_tasks:
            task.cancel()
        if self.redis:
            await self.redis.close()
        if self.pg:
            await self.pg.close()
        print("[SIM] Goodbye")

    async def run(self):
        await self.connect_redis()
        await self.connect_db()
        await self.register_vehicles()

        # Start stats reporter
        stats_task = asyncio.create_task(self.stats_reporter())

        # Spawn vehicles
        await self.spawn_vehicles()

        # Wait for all vehicle tasks
        try:
            await asyncio.gather(*self.vehicle_tasks)
        except asyncio.CancelledError:
            pass
        finally:
            stats_task.cancel()
            await self.shutdown()


async def main():
    manager = FleetManager()

    def signal_handler():
        print("\n[SIM] Signal received, stopping...")
        asyncio.create_task(manager.shutdown())

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            # Windows
            signal.signal(sig, lambda s, f: asyncio.create_task(manager.shutdown()))

    try:
        await manager.run()
    except asyncio.CancelledError:
        pass


if __name__ == "__main__":
    asyncio.run(main())