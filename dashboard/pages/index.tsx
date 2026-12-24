import { useEffect, useRef, useState } from 'react';

import wsManager from '../lib/websocket';
import { applyReadings, findVehicles, isOnline, mergeList } from '../lib/vehicles';
import type { Reading, SortKey, Vehicle } from '../lib/vehicles';
import dynamic from 'next/dynamic';
import VehicleCard from '../components/VehicleCard';
import AlertsPanel from '../components/AlertsPanel';

const FleetMap = dynamic(() => import('../components/FleetMap'), { ssr: false });

interface Alert {
  id: number;
  time: string;
  vehicle_id: string;
  alert_type: string;
  severity: string;
  message: string;
}

interface FleetStats {
  total_vehicles: number;
  active_vehicles: number;
  avg_battery_level: number;
  total_alerts: number;
  messages_per_sec: number;
}

export default function Home() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [stats, setStats] = useState<FleetStats | null>(null);
  const [connected, setConnected] = useState(false);
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState<SortKey>('id');
  // Newest reading of each vehicle that is not on the screen yet.
  const waiting = useRef(new Map<string, Reading>());

  useEffect(() => {
    // Fetch initial data via REST
    fetch('/api/vehicles').then(r => r.json()).then(list => setVehicles(shown => mergeList(shown, list))).catch(() => {});
    fetch('/api/stats').then(r => r.json()).then(setStats).catch(() => {});
    fetch('/api/alerts').then(r => r.json()).then(setAlerts).catch(() => {});

    // Connect WebSocket
    wsManager.connect();
    const unsubTelemetry = wsManager.onTelemetry((data: any) => {
      if (Array.isArray(data?.vehicles)) {
        setVehicles(shown => mergeList(shown, data.vehicles));
      } else if (data?.vehicle_id) {
        waiting.current.set(data.vehicle_id, data);
      }
    });
    // Draw all new readings together twice a second. The whole fleet sends about 25 a second.
    const drawing = setInterval(() => {
      if (waiting.current.size === 0) return;
      const readings = [...waiting.current.values()];
      waiting.current.clear();
      setVehicles(shown => applyReadings(shown, readings));
    }, 500);
    const unsubAlert = wsManager.onAlert((alert: Alert) => {
      setAlerts(prev => [alert, ...prev].slice(0, 100));
    });
    const unsubConnect = wsManager.onConnect(() => setConnected(true));
    const unsubDisconnect = wsManager.onDisconnect(() => setConnected(false));

    // Poll REST for updates
    const interval = setInterval(async () => {
      try {
        const [vehRes, statsRes, alertsRes] = await Promise.all([
          fetch('/api/vehicles'),
          fetch('/api/stats'),
          fetch('/api/alerts'),
        ]);
        if (vehRes.ok) {
          const list: Vehicle[] = await vehRes.json();
          setVehicles(shown => mergeList(shown, list));
        }
        if (statsRes.ok) setStats(await statsRes.json());
        if (alertsRes.ok) setAlerts(await alertsRes.json());
      } catch {}
    }, 10000);

    return () => {
      clearInterval(interval);
      clearInterval(drawing);
      unsubTelemetry();
      unsubAlert();
      unsubConnect();
      unsubDisconnect();
    };
  }, []);

  const activeCount = vehicles.filter(v => isOnline(v)).length;
  const found = findVehicles(vehicles, search, sort);

  return (
    <div className="min-h-screen bg-fleet-bg p-4">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-xl font-bold text-fleet-text">
          Fleet Telemetry Monitor
        </h1>
        <div className="flex items-center gap-2 text-sm">
          <span className={`w-2 h-2 rounded-full ${connected ? 'bg-green-500' : 'bg-red-500'}`} />
          <span className="text-fleet-muted">{connected ? 'Live' : 'Disconnected'}</span>
        </div>
      </div>

      {/* Stats Bar */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-fleet-muted text-xs uppercase">Vehicles</div>
          <div className="text-2xl font-bold">{stats?.total_vehicles || vehicles.length}</div>
          <div className="text-xs text-green-500">{activeCount} active</div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-fleet-muted text-xs uppercase">Avg Battery</div>
          <div className={`text-2xl font-bold ${(stats?.avg_battery_level || 0) > 60 ? 'text-green-500' : (stats?.avg_battery_level || 0) > 30 ? 'text-yellow-500' : 'text-red-500'}`}>
            {stats?.avg_battery_level ?? '-'}%
          </div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-fleet-muted text-xs uppercase">Alerts (1h)</div>
          <div className="text-2xl font-bold text-red-500">{stats?.total_alerts ?? alerts.length}</div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-fleet-muted text-xs uppercase">Msg/s</div>
          <div className="text-2xl font-bold text-fleet-blue">{stats?.messages_per_sec ?? '-'}</div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex flex-col lg:flex-row gap-4">
        {/* Map + Vehicle Grid */}
        <div className="flex-1 min-w-0 space-y-4">
          <div className="bg-fleet-card border border-fleet-border rounded-lg overflow-hidden" style={{ height: '400px' }}>
            <FleetMap vehicles={vehicles} />
          </div>

          <div className="flex flex-wrap items-center gap-3 text-sm">
            <input
              type="search"
              aria-label="Search vehicles"
              placeholder="Search number or model"
              value={search}
              onChange={event => setSearch(event.target.value)}
              className="flex-1 min-w-[180px] h-9 px-3 rounded-lg bg-fleet-card border border-fleet-border text-fleet-text placeholder:text-fleet-muted"
            />
            <label className="flex items-center gap-2 text-fleet-muted">
              Order
              <select
                value={sort}
                onChange={event => setSort(event.target.value as SortKey)}
                className="h-9 px-2 rounded-lg bg-fleet-card border border-fleet-border text-fleet-text"
              >
                <option value="id">Vehicle number</option>
                <option value="battery">Lowest battery first</option>
                <option value="temperature">Hottest motor first</option>
              </select>
            </label>
            <span className="text-fleet-muted" role="status">
              {found.length} of {vehicles.length} vehicles
            </span>
          </div>

          <div className="grid grid-cols-[repeat(auto-fill,minmax(180px,1fr))] gap-3">
            {found.map(v => (
              <VehicleCard key={v.vehicle_id} vehicle={v} />
            ))}
          </div>
        </div>

        {/* Alerts Sidebar */}
        <div className="lg:w-80">
          <AlertsPanel alerts={alerts} />
        </div>
      </div>
    </div>
  );
}