import L from "leaflet";
import iconRetina from "leaflet/dist/images/marker-icon-2x.png";
import icon from "leaflet/dist/images/marker-icon.png";
import iconShadow from "leaflet/dist/images/marker-shadow.png";
import { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";
import type { GeoAnalyzerPoint } from "../../api/client";

const US_CENTER: L.LatLngExpression = [39.8283, -98.5795];
const US_ZOOM = 4;

const defaultIcon = L.icon({
  iconUrl: icon,
  iconRetinaUrl: iconRetina,
  shadowUrl: iconShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  shadowSize: [41, 41],
});

L.Marker.prototype.options.icon = defaultIcon;

function FitBounds({ points }: { points: GeoAnalyzerPoint[] }) {
  const map = useMap();

  useEffect(() => {
    if (points.length === 0) {
      map.setView(US_CENTER, US_ZOOM);
      return;
    }
    const bounds = L.latLngBounds(
      points.map((p) => [p.lat, p.lng] as L.LatLngTuple),
    );
    map.fitBounds(bounds, { maxZoom: 12, padding: [32, 32] });
  }, [points, map]);

  return null;
}

interface GeoAnalyzerMapProps {
  points: GeoAnalyzerPoint[];
  mapped: number;
  skipped: number;
}

export default function GeoAnalyzerMap({
  points,
  mapped,
  skipped,
}: GeoAnalyzerMapProps) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-3 text-sm text-slate-600">
        <span>
          <span className="font-medium text-slate-900">{mapped}</span> location
          {mapped !== 1 ? "s" : ""} mapped
        </span>
        {skipped > 0 ? (
          <span className="text-amber-700">
            {skipped} row{skipped !== 1 ? "s" : ""} skipped (no coords)
          </span>
        ) : null}
      </div>
      <div className="overflow-hidden rounded-lg border border-slate-200">
        <MapContainer
          center={US_CENTER}
          zoom={US_ZOOM}
          className="h-[28rem] w-full z-0"
          scrollWheelZoom
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <FitBounds points={points} />
          {points.map((p) => (
            <Marker key={p.signal_key} position={[p.lat, p.lng]}>
              <Popup>
                <div className="text-sm space-y-1">
                  {p.label ? (
                    <div className="font-medium text-slate-900">{p.label}</div>
                  ) : null}
                  <div className="font-mono text-xs text-slate-600 break-all">
                    {p.signal_key}
                  </div>
                  <div className="text-xs text-slate-500">
                    {p.lat.toFixed(5)}, {p.lng.toFixed(5)}
                  </div>
                </div>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
      </div>
    </div>
  );
}
