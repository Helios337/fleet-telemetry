# Fleet Telemetry Simulator + Battery Health Monitor

Real-time EV fleet telemetry pipeline: 50 simulated vehicles stream sensor data
via Redis into TimescaleDB, with anomaly detection and a live dashboard.

## Architecture

```
┌─────────────┐    Redis pub/sub    ┌────────────┐    batch insert    ┌──────────────┐
│  Simulator  │ ──────────────────▶ │  Ingester  │ ──────────────────▶ │  TimescaleDB │
│  (50 veh.)  │   telemetry:raw     │  (buffers) │                     │  (hypertable)│
└─────────────┘                     └────────────┘                     └──────┬───────┘
       │                                                                      │
       │ alerts:raw                                                           │
       ▼                                                                      ▼
┌─────────────┐◀──────────── WS ──────────┐  ┌──────────────────────────────┐
│  Dashboard  │                            │  │  FastAPI                    │
│  (Next.js)  │ ───── REST /api/ ────────▶ │  ├─ GET /api/vehicles          │
│  map+charts │                            │  ├─ GET /api/vehicles/{id}/... │
└─────────────┘                            │  ├─ GET /api/alerts            │
                                           │  ├─ GET /api/stats             │
                                           │  ├─ WS /ws (real-time push)   │
                                           │  └─ Anomaly Detector (z-score)│
                                           └──────────────────────────────┘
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
GET  /api/vehicles/{id}/telemetry?range=1h  — time-bucketed telemetry
GET  /api/vehicles/{id}/alerts              — alerts for a vehicle
GET  /api/vehicles/{id}                     — latest + alerts for a vehicle
GET  /api/alerts?limit=50                   — all recent alerts
GET  /api/stats                             — fleet-wide statistics
WS   /ws                                    — real-time telemetry + alerts stream
```

## Dashboard Features

- **Live map**: vehicle positions colored by battery health (green/yellow/red)
- **Stats bar**: total vehicles, avg battery, alert count, messages/sec
- **Vehicle cards**: battery bar, motor temp, speed for each vehicle
- **Alerts sidebar**: color-coded by severity (critical/warning/info)
- **Vehicle detail**: battery gauge, 4 charts (battery, temp, speed, energy), alerts history

## Anomaly Detection

Rolling z-score (window=20 readings) on motor temp, voltage, energy consumption, and current.
Anomaly threshold: z > 3.0.

| Metric | Critical | Warning | Info |
|--------|----------|---------|------|
| motor_temp_c | > 100°C | — | — |
| voltage_v | — | < 300V | — |
| energy_consumption_kwh | — | — | > 2.0 kWh |
| current_a | — | > 300A | — |

## Simulated Driving Profiles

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
├── docker-compose.yml
└── README.md
```