import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import { Line, Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale, LinearScale, PointElement, LineElement, BarElement,
  Title, Tooltip, Legend, Filler,
} from 'chart.js';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, BarElement, Title, Tooltip, Legend, Filler);

import BatteryHealthGauge from '../../components/BatteryHealthGauge';

interface Telemetry {
  time: string;
  battery_level: number;
  motor_temp_c: number;
  speed_kmh: number;
  energy_consumption_kwh: number;
  voltage_v: number;
  current_a: number;
}

interface Alert {
  id: number;
  time: string;
  alert_type: string;
  severity: string;
  value: number;
  threshold: number;
  message: string;
}

const chartOptions = (label: string, color: string, yMin?: number) => ({
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    x: {
      ticks: { color: '#64748b', maxTicksLimit: 10, font: { size: 10 } },
      grid: { color: '#1e1e2a' },
    },
    y: {
      min: yMin,
      ticks: { color: '#64748b', font: { size: 10 } },
      grid: { color: '#1e1e2a' },
    },
  },
});

export default function VehicleDetail() {
  const router = useRouter();
  const { id } = router.query;
  const [telemetry, setTelemetry] = useState<Telemetry[]>([]);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [latest, setLatest] = useState<Telemetry | null>(null);

  useEffect(() => {
    if (!id) return;

    const fetchData = async () => {
      try {
        const [telRes, alertRes] = await Promise.all([
          fetch(`/api/vehicles/${id}/telemetry?range=2`),
          fetch(`/api/vehicles/${id}/alerts`),
        ]);
        if (telRes.ok) {
          const data: Telemetry[] = await telRes.json();
          setTelemetry(data);
          if (data.length > 0) setLatest(data[0]);
        }
        if (alertRes.ok) setAlerts(await alertRes.json());
      } catch {}
    };

    fetchData();
    const interval = setInterval(fetchData, 5000);
    return () => clearInterval(interval);
  }, [id]);

  if (!id) return null;

  const reversed = [...telemetry].reverse();
  const labels = reversed.map(t => new Date(t.time).toLocaleTimeString());

  const batteryData = {
    labels,
    datasets: [{
      label: 'Battery %',
      data: reversed.map(t => t.battery_level),
      borderColor: '#22c55e',
      backgroundColor: 'rgba(34,197,94,0.1)',
      fill: true,
      tension: 0.3,
    }],
  };

  const tempData = {
    labels,
    datasets: [{
      label: 'Motor Temp °C',
      data: reversed.map(t => t.motor_temp_c),
      borderColor: '#ef4444',
      backgroundColor: 'rgba(239,68,68,0.1)',
      fill: true,
      tension: 0.3,
    }],
  };

  const speedData = {
    labels,
    datasets: [{
      label: 'Speed km/h',
      data: reversed.map(t => t.speed_kmh),
      borderColor: '#3b82f6',
      backgroundColor: 'rgba(59,130,246,0.1)',
      fill: true,
      tension: 0.3,
    }],
  };

  const energyData = {
    labels,
    datasets: [{
      label: 'Energy kWh',
      data: reversed.map(t => t.energy_consumption_kwh),
      backgroundColor: (ctx: any) => {
        const val = ctx.raw || 0;
        return val > 2.0 ? '#ef444488' : '#3b82f688';
      },
      borderRadius: 2,
    }],
  };

  return (
    <div className="min-h-screen bg-fleet-bg p-4">
      <div className="mb-4">
        <Link href="/" className="text-fleet-blue text-sm hover:underline">
          &larr; Back to fleet
        </Link>
        <h1 className="text-xl font-bold text-fleet-text mt-1">{id}</h1>
      </div>

      {/* Current Stats */}
      {latest && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
          <div className="bg-fleet-card border border-fleet-border rounded-lg p-3 flex flex-col items-center">
            <div className="text-xs text-fleet-muted mb-1">Battery</div>
            <BatteryHealthGauge level={latest.battery_level} size={70} />
          </div>
          <div className="bg-fleet-card border border-fleet-border rounded-lg p-3 text-center">
            <div className="text-xs text-fleet-muted mb-1">Motor Temp</div>
            <div className={`text-xl font-bold ${latest.motor_temp_c > 100 ? 'text-red-500' : latest.motor_temp_c > 80 ? 'text-yellow-500' : 'text-green-500'}`}>
              {latest.motor_temp_c?.toFixed(1)}°C
            </div>
          </div>
          <div className="bg-fleet-card border border-fleet-border rounded-lg p-3 text-center">
            <div className="text-xs text-fleet-muted mb-1">Speed</div>
            <div className="text-xl font-bold text-fleet-blue">{latest.speed_kmh?.toFixed(0)} km/h</div>
          </div>
          <div className="bg-fleet-card border border-fleet-border rounded-lg p-3 text-center">
            <div className="text-xs text-fleet-muted mb-1">Voltage</div>
            <div className={`text-xl font-bold ${latest.voltage_v < 300 ? 'text-red-500' : 'text-fleet-text'}`}>
              {latest.voltage_v?.toFixed(0)}V
            </div>
          </div>
          <div className="bg-fleet-card border border-fleet-border rounded-lg p-3 text-center">
            <div className="text-xs text-fleet-muted mb-1">Energy</div>
            <div className="text-xl font-bold text-yellow-500">{latest.energy_consumption_kwh?.toFixed(2)} kWh</div>
          </div>
        </div>
      )}

      {/* Charts */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-xs text-fleet-muted mb-2">Battery Level Over Time</div>
          <div style={{ height: '200px' }}>
            <Line data={batteryData} options={chartOptions('Battery %', '#22c55e', 0)} />
          </div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-xs text-fleet-muted mb-2">Motor Temperature</div>
          <div style={{ height: '200px' }}>
            <Line data={tempData} options={chartOptions('Temp °C', '#ef4444')} />
          </div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-xs text-fleet-muted mb-2">Speed</div>
          <div style={{ height: '200px' }}>
            <Line data={speedData} options={chartOptions('Speed', '#3b82f6', 0)} />
          </div>
        </div>
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <div className="text-xs text-fleet-muted mb-2">Energy Consumption</div>
          <div style={{ height: '200px' }}>
            <Bar data={energyData} options={chartOptions('Energy', '#3b82f6', 0)} />
          </div>
        </div>
      </div>

      {/* Alerts */}
      {alerts.length > 0 && (
        <div className="bg-fleet-card border border-fleet-border rounded-lg p-3">
          <h3 className="text-sm font-semibold text-fleet-text mb-2">Alerts</h3>
          <div className="space-y-2">
            {alerts.map(a => (
              <div key={a.id} className="flex items-center gap-2 text-xs text-fleet-muted p-2 bg-fleet-bg rounded">
                <span className={`w-1.5 h-1.5 rounded-full ${
                  a.severity === 'critical' ? 'bg-red-500' :
                  a.severity === 'warning' ? 'bg-yellow-500' : 'bg-blue-500'
                }`} />
                <span>{a.message}</span>
                <span className="ml-auto">{new Date(a.time).toLocaleTimeString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}