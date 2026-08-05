import { useEffect, useState } from 'react';
import { Chart as ChartJS, CategoryScale, LinearScale, PointElement, LineElement, BarElement, Title, Tooltip, Legend, Filler } from 'chart.js';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, Title, Tooltip, Legend, Filler);

import wsManager from '../lib/websocket';
import dynamic from 'next/dynamic';
import VehicleCard from '../components/VehicleCard';
import AlertsPanel from '../components/AlertsPanel';

const FleetMap = dynamic(() => import('../components/FleetMap'), { ssr: false });

interface Vehicle {
  vehicle_id: string;
  model: string;
  battery_level: number;
  motor_temp_c: number;
  speed_kmh: number;
  latitude: number;
  longitude: number;
  last_seen: string;
}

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

  useEffect(() => {
    // Fetch initial data via REST
    fetch('/api/vehicles').then(r => r.json()).then(setVehicles).catch(() => {});
    fetch('/api/stats').then(r => r.json()).then(setStats).catch(() => {});
    fetch('/api/alerts').then(r => r.json()).then(setAlerts).catch(() => {});

    // Connect WebSocket
    wsManager.connect();
    const unsubTelemetry = wsManager.onTelemetry((data: any) => {
      if (Array.isArray(data?.vehicles)) {
        setVehicles(data.vehicles);
      }
    });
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
        if (vehRes.ok) setVehicles(await vehRes.json());
        if (statsRes.ok) setStats(await statsRes.json());
        if (alertsRes.ok) setAlerts(await alertsRes.json());
      } catch {}
    }, 10000);

    return () => {
      clearInterval(interval);
      unsubTelemetry();
      unsubAlert();
      unsubConnect();
      unsubDisconnect();
    };
  }, []);

  const activeCount = vehicles.filter(v => {
    if (!v.last_seen) return false;
    const diff = (Date.now() - new Date(v.last_seen).getTime()) / 1000;
    return diff < 30;
  }).length;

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
      <div className="grid grid-cols-4 gap-3 mb-4">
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
      <div className="flex gap-4">
        {/* Map + Vehicle Grid */}
        <div className="flex-1 space-y-4">
          <div className="bg-fleet-card border border-fleet-border rounded-lg overflow-hidden" style={{ height: '400px' }}>
            <FleetMap vehicles={vehicles} />
          </div>

          <div className="grid grid-cols-4 gap-3">
            {vehicles.slice(0, 20).map(v => (
              <VehicleCard key={v.vehicle_id} vehicle={v} />
            ))}
          </div>
        </div>

        {/* Alerts Sidebar */}
        <div className="w-80">
          <AlertsPanel alerts={alerts} />
        </div>
      </div>
    </div>
  );
}