import { useRouter } from 'next/router';

interface Vehicle {
  vehicle_id: string;
  model?: string;
  battery_level: number;
  motor_temp_c: number;
  speed_kmh: number;
  last_seen?: string;
}

function getBatteryColor(level: number): string {
  if (level > 60) return '#22c55e';
  if (level > 30) return '#eab308';
  return '#ef4444';
}

function getTempColor(temp: number): string {
  if (temp > 100) return '#ef4444';
  if (temp > 80) return '#eab308';
  return '#22c55e';
}

export default function VehicleCard({ vehicle }: { vehicle: Vehicle }) {
  const router = useRouter();
  const isOnline = vehicle.last_seen
    ? (Date.now() - new Date(vehicle.last_seen).getTime()) / 1000 < 30
    : true;

  return (
    <div
      className="bg-fleet-card border border-fleet-border rounded-lg p-3 cursor-pointer hover:border-fleet-blue/50 transition-colors"
      onClick={() => router.push(`/vehicle/${vehicle.vehicle_id}`)}
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-mono text-fleet-text">{vehicle.vehicle_id}</span>
        <span className={`text-xs ${isOnline ? 'text-green-500' : 'text-red-500'}`}>
          {isOnline ? '●' : '○'}
        </span>
      </div>
      {vehicle.model && (
        <div className="text-xs text-fleet-muted mb-2">{vehicle.model}</div>
      )}

      {/* Battery bar */}
      <div className="mb-2">
        <div className="flex justify-between text-xs mb-0.5">
          <span className="text-fleet-muted">Battery</span>
          <span style={{ color: getBatteryColor(vehicle.battery_level) }}>
            {vehicle.battery_level?.toFixed(1)}%
          </span>
        </div>
        <div className="h-1.5 bg-gray-800 rounded-full overflow-hidden">
          <div
            className="h-full rounded-full transition-all duration-500"
            style={{
              width: `${Math.min(vehicle.battery_level || 0, 100)}%`,
              backgroundColor: getBatteryColor(vehicle.battery_level),
            }}
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-1 text-xs">
        <div>
          <span className="text-fleet-muted">Temp: </span>
          <span style={{ color: getTempColor(vehicle.motor_temp_c) }}>
            {vehicle.motor_temp_c?.toFixed(1)}°C
          </span>
        </div>
        <div className="text-right">
          <span className="text-fleet-muted">Speed: </span>
          <span className="text-fleet-text">{vehicle.speed_kmh?.toFixed(0)} km/h</span>
        </div>
      </div>
    </div>
  );
}