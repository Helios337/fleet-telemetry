export interface Vehicle {
  vehicle_id: string;
  model?: string;
  battery_level?: number;
  motor_temp_c?: number;
  speed_kmh?: number;
  latitude?: number;
  longitude?: number;
  last_seen?: string;
}

/** One message from the simulator. It describes a single vehicle at one moment. */
export interface Reading extends Omit<Vehicle, 'model' | 'last_seen'> {
  time: string;
}

export type SortKey = 'id' | 'battery' | 'temperature';

const seenAt = (vehicle: Vehicle) => (vehicle.last_seen ? Date.parse(vehicle.last_seen) : 0);

/** Update the vehicles that sent a new reading. A vehicle that is not in the list yet is added. */
export function applyReadings(vehicles: Vehicle[], readings: Iterable<Reading>): Vehicle[] {
  const byId = new Map(vehicles.map(vehicle => [vehicle.vehicle_id, vehicle]));
  for (const reading of readings) {
    const { vehicle_id, battery_level, motor_temp_c, speed_kmh, latitude, longitude, time } = reading;
    byId.set(vehicle_id, {
      ...byId.get(vehicle_id),
      vehicle_id, battery_level, motor_temp_c, speed_kmh, latitude, longitude, last_seen: time,
    });
  }
  return [...byId.values()];
}

/**
 * Take the list from the database, but keep live readings that are newer.
 * The database is a few seconds behind, because readings are written in batches.
 */
export function mergeList(current: Vehicle[], fromDatabase: Vehicle[]): Vehicle[] {
  const live = new Map(current.map(vehicle => [vehicle.vehicle_id, vehicle]));
  return fromDatabase.map(vehicle => {
    const newest = live.get(vehicle.vehicle_id);
    return newest && seenAt(newest) > seenAt(vehicle) ? { ...vehicle, ...newest, model: vehicle.model } : vehicle;
  });
}

/** The vehicles that match the search, in the chosen order. Vehicles without a reading come last. */
export function findVehicles(vehicles: Vehicle[], search: string, sort: SortKey): Vehicle[] {
  const wanted = search.trim().toLowerCase();
  const order: Record<SortKey, (vehicle: Vehicle) => number> = {
    id: () => 0,
    battery: vehicle => vehicle.battery_level ?? Infinity,
    temperature: vehicle => -(vehicle.motor_temp_c ?? -Infinity),
  };
  return vehicles
    .filter(({ vehicle_id, model }) => `${vehicle_id} ${model ?? ''}`.toLowerCase().includes(wanted))
    .sort((a, b) => {
      const [first, second] = [order[sort](a), order[sort](b)];
      return first === second ? a.vehicle_id.localeCompare(b.vehicle_id) : first - second;
    });
}

export function isOnline(vehicle: Vehicle, now: number = Date.now()): boolean {
  return now - seenAt(vehicle) < 30_000;
}
