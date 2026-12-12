import { useEffect } from "react";
import L from "leaflet";
import { GeoJSON, MapContainer, useMap } from "react-leaflet";
import type { GeoJsonObject } from "geojson";
import "leaflet/dist/leaflet.css";
import land from "./natural-earth-land.json";
import { hasPosition } from "./types";
import type { AircraftState, Plottable } from "./types";

function position(state: Plottable): L.LatLngTuple {
  return [state.latitude, state.longitude];
}

function Graticule() {
  const map = useMap();
  useEffect(() => {
    const lines: L.LatLngTuple[][] = [];
    for (let lon = -180; lon <= 180; lon += 30) lines.push([[-80, lon], [80, lon]]);
    for (let lat = -60; lat <= 60; lat += 30) lines.push([[lat, -180], [lat, 180]]);
    const layer = L.polyline(lines, { interactive: false, weight: 1, color: "#7f9692", opacity: 0.4 }).addTo(map);
    return () => { layer.remove(); };
  }, [map]);
  return null;
}

function Observations({ records, selected, onSelect }: {
  records: Plottable[];
  selected: AircraftState | null;
  onSelect: (state: AircraftState) => void;
}) {
  const map = useMap();

  useEffect(() => {
    const group = L.layerGroup().addTo(map);
    for (const record of records) {
      L.circleMarker(position(record), {
        radius: 3.5,
        weight: 1,
        color: "#fff8ea",
        fillColor: record.on_ground === true ? "#215364" : record.on_ground === false ? "#9c3c23" : "#50595b",
        fillOpacity: 0.8,
      }).on("click", () => onSelect(record)).addTo(group);
    }
    if (records.length) {
      map.fitBounds(L.latLngBounds(records.map(position)), { padding: [28, 28], maxZoom: 6, animate: false });
    }
    return () => { group.remove(); };
  }, [map, records, onSelect]);

  useEffect(() => {
    if (!selected || !hasPosition(selected)) return;
    const ring = L.circleMarker(position(selected), {
      radius: 9, weight: 2, color: "#142f37", fill: false, interactive: false,
    }).addTo(map);
    return () => { ring.remove(); };
  }, [map, selected]);
  return null;
}

export default function AirspaceMap(props: Parameters<typeof Observations>[0]) {
  return <div className="map-frame" role="region" aria-label="Aircraft observation map">
    <MapContainer center={[26, 0]} zoom={2} minZoom={0} maxZoom={9} zoomSnap={0.25}
      maxBounds={[[-85, -180], [85, 180]]}
      preferCanvas zoomAnimation={false} scrollWheelZoom={false} className="map">
      <GeoJSON data={land as unknown as GeoJsonObject} interactive={false}
        attribution='Made with <a href="https://www.naturalearthdata.com/">Natural Earth</a>'
        style={{ color: "#89988c", weight: 1, fillColor: "#ede7d4", fillOpacity: 1 }}
      />
      <Graticule />
      <Observations {...props} />
    </MapContainer>
  </div>;
}
