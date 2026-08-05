CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id TEXT PRIMARY KEY,
    model TEXT NOT NULL DEFAULT 'Model Y',
    battery_capacity_kwh REAL DEFAULT 75.0,
    firmware_version TEXT DEFAULT 'v12.5',
    registered_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS telemetry (
    time TIMESTAMPTZ NOT NULL,
    vehicle_id TEXT NOT NULL,
    battery_level REAL,
    motor_temp_c REAL,
    speed_kmh REAL,
    energy_consumption_kwh REAL,
    latitude REAL,
    longitude REAL,
    voltage_v REAL,
    current_a REAL,
    ambient_temp_c REAL,
    tire_pressure_psi REAL
);

SELECT create_hypertable('telemetry', 'time', chunk_time_interval => INTERVAL '1 hour', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_telemetry_vehicle_time ON telemetry (vehicle_id, time DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    time TIMESTAMPTZ NOT NULL,
    vehicle_id TEXT NOT NULL,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    value REAL,
    threshold REAL,
    message TEXT
);