import { useEffect, useRef } from 'react';
import L from 'leaflet';

import type { Vehicle } from '../lib/vehicles';

interface FleetMapProps {
  vehicles: Vehicle[];
}

function getBatteryColor(level: number): string {
  if (level > 60) return '#22c55e';
  if (level > 30) return '#eab308';
  return '#ef4444';
}

function createIcon(color: string): L.DivIcon {
  return L.divIcon({
    className: 'vehicle-marker',
    html: `<div style="
      width:14px;height:14px;border-radius:50%;
      background:${color};
      border:2px solid #0a0a0f;
      box-shadow:0 0 6px ${color}66;
    "></div>`,
    iconSize: [14, 14],
    iconAnchor: [7, 7],
  });
}

const tooltip = (v: Vehicle) => `${v.vehicle_id} | ${v.battery_level?.toFixed(1)}%`;

const popup = (v: Vehicle) => `
  <div style="color:#111;font-size:12px;">
    <b>${v.vehicle_id}</b><br/>
    ${v.model || ''}<br/>
    Battery: ${v.battery_level?.toFixed(1)}%<br/>
    Speed: ${v.speed_kmh?.toFixed(0)} km/h<br/>
    Temp: ${v.motor_temp_c?.toFixed(1)}°C<br/>
    <a href="/vehicle/${v.vehicle_id}">Open this vehicle</a>
  </div>
`;

export default function FleetMap({ vehicles }: FleetMapProps) {
  const mapRef = useRef<L.Map | null>(null);
  const markersRef = useRef<Map<string, L.Marker>>(new Map());

  useEffect(() => {
    if (mapRef.current) return;

    const map = L.map('fleet-map', {
      center: [22.2563, 84.8491],
      zoom: 14,
      zoomControl: false,
    });
    map.attributionControl.setPrefix(false);

    // OpenStreetMap needs no key, but its licence requires the credit on the map.
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      // The markers were removed together with the map.
      markersRef.current.clear();
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const markerMap = markersRef.current;

    // Remove markers for vehicles no longer present
    const currentIds = new Set(vehicles.map(v => v.vehicle_id));
    markerMap.forEach((marker, id) => {
      if (!currentIds.has(id)) {
        map.removeLayer(marker);
        markerMap.delete(id);
      }
    });

    // Add/update markers
    vehicles.forEach(v => {
      if (!v.latitude || !v.longitude) return;

      const existing = markerMap.get(v.vehicle_id);
      const color = getBatteryColor(v.battery_level);
      const icon = createIcon(color);

      if (existing) {
        existing.setLatLng([v.latitude, v.longitude]);
        existing.setIcon(icon);
        existing.setTooltipContent(tooltip(v));
        existing.setPopupContent(popup(v));
      } else {
        const marker = L.marker([v.latitude, v.longitude], { icon })
          .addTo(map)
          .bindTooltip(tooltip(v), {
            direction: 'top',
            offset: L.point(0, -10),
            className: 'vehicle-tooltip',
          });
        marker.bindPopup(popup(v));
        markerMap.set(v.vehicle_id, marker);
      }
    });
  }, [vehicles]);

  return (
    <div id="fleet-map" style={{ width: '100%', height: '100%' }} />
  );
}