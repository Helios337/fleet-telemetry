import Link from 'next/link';

import { isOnline } from '../lib/vehicles';
import type { Vehicle } from '../lib/vehicles';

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
  const online = isOnline(vehicle);

  return (
    <Link
      href={`/vehicle/${vehicle.vehicle_id}`}
      className="block bg-fleet-card border border-fleet-border rounded-lg p-3 hover:border-fleet-blue/50 transition-colors"
    >
      <div className="flex items-center justify-between mb-2">
        <span className="text-sm font-mono text-fleet-text">{vehicle.vehicle_id}</span>
        <span
          className={`text-xs ${online ? 'text-green-500' : 'text-red-500'}`}
          role="img"
          aria-label={online ? 'Online' : 'Offline'}
        >
          {online ? '●' : '○'}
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

      <div className="flex justify-between gap-1 text-xs whitespace-nowrap">
        <div>
          <span className="text-fleet-muted">Temp: </span>
          <span style={{ color: getTempColor(vehicle.motor_temp_c) }}>
            {vehicle.motor_temp_c?.toFixed(0)}°C
          </span>
        </div>
        <div>
          <span className="text-fleet-muted">Speed: </span>
          <span className="text-fleet-text">{vehicle.speed_kmh?.toFixed(0)} km/h</span>
        </div>
      </div>
    </Link>
  );
}
