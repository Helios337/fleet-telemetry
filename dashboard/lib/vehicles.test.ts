import assert from 'node:assert/strict';
import { test } from 'node:test';

import { applyReadings, findVehicles, isOnline, mergeList } from './vehicles.ts';

const at = (second: number) => new Date(Date.UTC(2026, 0, 1, 0, 0, second)).toISOString();
const reading = (vehicle_id: string, second: number, battery_level = 50) => ({
  time: at(second), vehicle_id, battery_level, motor_temp_c: 70, speed_kmh: 40, latitude: 22.2, longitude: 84.8,
  // The simulator also sends these. They are not shown, so they must not end up in the list.
  voltage_v: 350, tire_pressure_psi: 42,
});
const ids = (vehicles: { vehicle_id: string }[]) => vehicles.map(vehicle => vehicle.vehicle_id);

test('a live reading of one vehicle updates that vehicle and keeps its model', () => {
  const before = [{ vehicle_id: 'V-0001', model: 'Model Y', battery_level: 80 }, { vehicle_id: 'V-0002', battery_level: 60 }];
  const after = applyReadings(before, [reading('V-0001', 5, 79)]);
  assert.deepEqual(after[0], {
    vehicle_id: 'V-0001', model: 'Model Y', battery_level: 79, motor_temp_c: 70, speed_kmh: 40,
    latitude: 22.2, longitude: 84.8, last_seen: at(5),
  });
  assert.equal(after[1], before[1]);
  assert.equal(before[0].battery_level, 80, 'the old list must not change');
});

test('a vehicle that appears for the first time is added', () => {
  assert.deepEqual(ids(applyReadings([], [reading('V-0051', 1)])), ['V-0051']);
});

test('the slower database list does not undo a newer live reading', () => {
  const live = applyReadings([], [reading('V-0001', 9, 70), reading('V-0002', 1, 70)]);
  const merged = mergeList(live, [
    { vehicle_id: 'V-0001', model: 'Model Y', battery_level: 75, last_seen: at(4) },
    { vehicle_id: 'V-0002', model: 'Cybertruck', battery_level: 65, last_seen: at(4) },
  ]);
  assert.deepEqual(merged.map(vehicle => [vehicle.model, vehicle.battery_level]), [['Model Y', 70], ['Cybertruck', 65]]);
});

test('search looks at the number and the model', () => {
  const vehicles = [{ vehicle_id: 'V-0010', model: 'Model Y' }, { vehicle_id: 'V-0002', model: 'Cybertruck' }];
  assert.deepEqual(ids(findVehicles(vehicles, ' cyber ', 'id')), ['V-0002']);
  assert.deepEqual(ids(findVehicles(vehicles, '0010', 'id')), ['V-0010']);
  assert.deepEqual(ids(findVehicles(vehicles, '', 'id')), ['V-0002', 'V-0010']);
  assert.deepEqual(findVehicles(vehicles, 'truck 9', 'id'), []);
});

test('the vehicles that need attention come first, and silent ones last', () => {
  const vehicles = [
    { vehicle_id: 'A' },
    { vehicle_id: 'B', battery_level: 90, motor_temp_c: 110 },
    { vehicle_id: 'C', battery_level: 15, motor_temp_c: 60 },
  ];
  assert.deepEqual(ids(findVehicles(vehicles, '', 'battery')), ['C', 'B', 'A']);
  assert.deepEqual(ids(findVehicles(vehicles, '', 'temperature')), ['B', 'C', 'A']);
});

test('a vehicle is online for 30 seconds after its last reading', () => {
  const now = Date.parse(at(40));
  assert.equal(isOnline({ vehicle_id: 'A', last_seen: at(11) }, now), true);
  assert.equal(isOnline({ vehicle_id: 'A', last_seen: at(10) }, now), false);
  assert.equal(isOnline({ vehicle_id: 'A' }, now), false);
});
