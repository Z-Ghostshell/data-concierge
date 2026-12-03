import L from "leaflet";
import { useEffect } from "react";
import { MapContainer, Marker, Popup, TileLayer, useMap } from "react-leaflet";

const US_CENTER: L.LatLngExpression = [39.8283, -98.5795];
const US_ZOOM = 4;

function pinIcon(color: string) {
  return L.divIcon({
    className: "",
    html: `<div style="
      width: 14px;
      height: 14px;
      background: ${color};
      border: 2px solid white;
      border-radius: 50%;
      box-shadow: 0 1px 4px rgba(0,0,0,0.35);
    "></div>`,
    iconSize: [14, 14],
    iconAnchor: [7, 7],
    popupAnchor: [0, -8],
  });
}

const pointIcon = pinIcon("#2563eb");

export interface GeoPointMapProps {
  lat: number;
  lng: number;
  label: string;
  detail?: string;
}

function FitPoint({ lat, lng }: { lat: number; lng: number }) {
  const map = useMap();

  useEffect(() => {
    map.setView([lat, lng], 14, { animate: false });
  }, [lat, lng, map]);

  return null;
}

export default function GeoPointMap({
  lat,
  lng,
  label,
  detail,
}: GeoPointMapProps) {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <MapContainer
        center={US_CENTER}
        zoom={US_ZOOM}
        className="h-64 w-full z-0"
        scrollWheelZoom={false}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitPoint lat={lat} lng={lng} />
        <Marker position={[lat, lng]} icon={pointIcon}>
          <Popup>
            <div className="space-y-1 text-sm">
              <div className="font-medium text-slate-900">{label}</div>
              {detail ? (
                <div className="text-xs text-slate-600">{detail}</div>
              ) : null}
              <div className="text-xs text-slate-500">
                {lat.toFixed(5)}, {lng.toFixed(5)}
              </div>
            </div>
          </Popup>
        </Marker>
      </MapContainer>
    </div>
  );
}
