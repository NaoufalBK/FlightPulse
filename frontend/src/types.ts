export type AircraftState = {
  icao24: string;
  callsign?: string | null;
  origin_country?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  baro_altitude?: number | null;
  velocity?: number | null;
  on_ground?: boolean | null;
  observation_time?: number | null;
  source: string;
};

export type StatesResponse = {
  source: string;
  observation_time?: number | null;
  returned_count: number;
  states: AircraftState[];
  quota?: Record<string, string>;
};

export type GoldReport = {
  metrics: {
    flights: number; aircraft: number; daily_average: number; peak_date: string; peak_flights: number;
    median_minutes: number | null; p90_minutes: number | null; valid_durations: number;
    airports: number; movements: number; routes: number; routed_flights: number;
    missing_endpoint: number; same_airport: number; route_coverage_pct: number; top10_route_pct: number | null;
  };
  daily: { date: string; flights: number; aircraft: number; change_pct: number | null }[];
  airports: { airport: string; arrivals: number; departures: number; movements: number; net_arrivals: number }[];
  routes: { origin: string; destination: string; flights: number }[];
  forecast: {
    date: string; ridge: number; weekly: number; ridge_mae: number; weekly_mae: number;
    backtest: { date: string; actual: number; ridge: number; weekly: number }[];
  } | null;
};

export type Overview = {
  gold?: GoldReport;
  source: string;
  observations: number;
  unique_aircraft: number;
  airborne: number;
  ground: number;
  unknown: number;
  archive_flights?: number;
  archive_aircraft?: number;
  archive_month?: string;
  daily_traffic?: { date: string; flights: number }[];
};

export type FlightRecord = {
  icao24: string | null;
  callsign: string | null;
  first_seen: number | null;
  last_seen: number | null;
  est_departure_airport: string | null;
  est_arrival_airport: string | null;
};

export type TrackResponse = {
  source: string;
  path: { time: number | null; latitude: number | null; longitude: number | null; baro_altitude: number | null }[];
};

export type PipelineStatus = { mode: string; configured: boolean; gold_ready: boolean; message: string };

export type Plottable = AircraftState & { latitude: number; longitude: number };

export function hasPosition(state: AircraftState): state is Plottable {
  return typeof state.latitude === "number" && Math.abs(state.latitude) <= 90
    && typeof state.longitude === "number" && Math.abs(state.longitude) <= 180;
}
