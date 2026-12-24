# Fleet Telemetry Simulator + Battery Health Monitor

Real-time EV fleet telemetry pipeline: 50 simulated vehicles stream sensor data
via Redis into TimescaleDB, with anomaly detection and a live dashboard.

![The dashboard with the live map, the vehicles and the alerts](docs/dashboard.png)

## Architecture

```mermaid
flowchart TD
    sim["Simulator<br/>50 vehicles, every 2 seconds"] -->|telemetry and alerts| redis["Redis pub/sub"]
    redis --> ingester["Ingester<br/>collects and writes in batches"]
    ingester --> db[("TimescaleDB")]
    redis --> detector["Anomaly detector<br/>rolling z-score, in the API"]
    detector --> db
    db --> api["FastAPI<br/>REST and WebSocket"]
    redis --> api
    detector --> api
    api --> dash["Next.js dashboard<br/>map, charts, alerts"]
```

## Quick Start

```bash
docker compose up
```

Wait ~30s for all services to initialize. Then:

- **Dashboard**: http://localhost:3000
- **API**: http://localhost:8000/api/vehicles
- **Health**: http://localhost:8000/api/health

## Services

| Service | Tech | Purpose |
|---------|------|---------|
| simulator | Python asyncio + Redis | 50 vehicles, telemetry every 2s |
| ingester | Python + asyncpg | Redis → TimescaleDB batch writer |
| api | FastAPI + asyncpg + Redis | REST endpoints + WebSocket + anomaly detection |
| dashboard | Next.js 15 + Chart.js + Leaflet | Live fleet map, per-vehicle charts, alerts |
| redis | Redis 7 | Pub/sub message broker |
| timescaledb | TimescaleDB 2 + PG16 | Time-series storage with hypertables |

## API Endpoints

```
GET  /api/vehicles                          — list all vehicles with latest telemetry
GET  /api/vehicles/{id}/telemetry?range=1   — telemetry of the last N hours
GET  /api/vehicles/{id}/alerts              — alerts for a vehicle
GET  /api/vehicles/{id}                     — latest + alerts for a vehicle
GET  /api/alerts?limit=50                   — all recent alerts
GET  /api/stats                             — fleet-wide statistics
WS   /ws                                    — real-time telemetry + alerts stream
```

## Test it

```bash
pip install -r tests/requirements.txt
python -m pytest tests
```

The tests cover the anomaly detector, the API, the live stream and the simulated vehicle.
They need no Docker, Redis or database.

The dashboard has its own tests, which need Node.js 22.18 or newer:

```bash
cd dashboard
npm install
npm test
npm run typecheck
```

With the services running, these three requests show whether data flows from end to end:

```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/stats
curl "http://localhost:8000/api/alerts?limit=5"
```

`/api/stats` should count 50 vehicles.
Run it again after a few seconds: the numbers should have moved.

## Dashboard Features

- **Live map**: vehicle positions colored by battery health (green/yellow/red)
- **Stats bar**: total vehicles, avg battery, alert count, messages/sec
- **Vehicle cards**: battery bar, motor temp, speed for each vehicle, updated twice a second
- **Search and order**: find a vehicle by number or model, or put the lowest battery or hottest motor first
- **Alerts sidebar**: color-coded by severity (critical/warning/info)
- **Vehicle detail**: battery gauge, 4 charts (battery, temp, speed, energy), alerts history

## Anomaly Detection

Rolling z-score (window=20 readings) on motor temp, voltage, energy consumption, and current.
Anomaly threshold: z > 3.0, and only for a change for the worse.
A hot motor that cools down quickly is not an alert.

| Metric | Critical | Warning | Info |
|--------|----------|---------|------|
| motor_temp_c | > 100°C | — | — |
| voltage_v | — | < 300V | — |
| energy_consumption_kwh | — | — | > 2.0 kWh |
| current_a | — | > 300A | — |

## Simulated Driving

A vehicle speeds up, cruises, slows down and waits, over and over.
At 10% battery it stops and charges to 90%.
The battery runs down and charges 10 times faster than a real one, so you can see both in a short demo.

| Model | Battery | Consumption |
|-------|---------|-------------|
| Model Y | 75 kWh | 0.15 kWh/km |
| Cybertruck | 123 kWh | 0.35 kWh/km |
| Model S Plaid | 100 kWh | 0.22 kWh/km |

## Dependencies

- Docker + Docker Compose
- Ports: 3000 (dashboard), 6379 (redis), 8000 (api), 5433 (timescaledb host)

## Project Structure

```
fleet-telemetry/
├── simulator/       # Vehicle telemetry generator
│   ├── config.py           # Profiles and parameter ranges
│   ├── vehicle.py          # Single vehicle physics simulation
│   └── fleet_manager.py    # Fleet orchestrator (N vehicles)
├── ingester/        # Redis → TimescaleDB pipeline
│   └── main.py
├── api/             # FastAPI + WebSocket + anomaly detection
│   ├── main.py, schemas.py, db.py, anomaly.py
├── dashboard/       # Next.js + Chart.js + Leaflet
│   ├── pages/, components/, lib/, styles/
├── scripts/
│   └── init-db.sql  # TimescaleDB schema
├── tests/           # pytest, no services needed
├── docker-compose.yml
└── README.md
```

## Licence

[MIT](LICENSE)
