import type { FlightRecord, Overview, PipelineStatus, StatesResponse, TrackResponse } from "./types";

export const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

type Parameter = string | number | boolean;
type Parameters = Record<string, Parameter | Parameter[]>;

export const operations = {
  overview: { path: "/api/analytics/overview", parameters: "No parameters. Historical mode includes the Gold report when available." },
  states: { path: "/api/aircraft/states", parameters: "callsign, icao24, timestamp, lamin, lomin, lamax, lomax, extended" },
  ownStates: { path: "/api/aircraft/own-states", parameters: "icao24, timestamp" },
  flights: { path: "/api/flights", parameters: "begin, end" },
  track: { path: "/api/aircraft/{icao24}/track", parameters: "icao24, timestamp" },
  arrivals: { path: "/api/airports/{icao}/arrivals", parameters: "icao, begin, end" },
  departures: { path: "/api/airports/{icao}/departures", parameters: "icao, begin, end" },
};

function requestUrl(path: string, parameters: Parameters = {}) {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(parameters)) {
    for (const item of Array.isArray(value) ? value : [value]) query.append(key, String(item));
  }
  return `${API_BASE}${path}${query.size ? `?${query}` : ""}`;
}

async function request<T>(url: string, signal = AbortSignal.timeout(45_000)): Promise<T> {
  const response = await fetch(url, { signal });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.[0]?.msg;
    throw new Error(detail || `API request failed (${response.status})`);
  }
  if (!response.headers.get("content-type")?.includes("application/json")) {
    throw new Error("The API returned an unexpected response. Check the API URL.");
  }
  return response.json();
}

export function fetchStates(filters?: Record<string, string>, signal?: AbortSignal) {
  return request<StatesResponse>(requestUrl(operations.states.path, filters), signal);
}

export function fetchOverview(signal?: AbortSignal) {
  return request<Overview>(requestUrl("/api/analytics/overview"), signal);
}

export function fetchTrack(icao24: string) {
  return request<TrackResponse>(requestUrl(`/api/aircraft/${encodeURIComponent(icao24)}/track`));
}

export function fetchFlights(icao24: string) {
  return request<FlightRecord[]>(requestUrl(`/api/aircraft/${encodeURIComponent(icao24)}/flights`));
}

export function fetchAirportFlights(icao: string, direction: "arrivals" | "departures") {
  return request<FlightRecord[]>(requestUrl(`/api/airports/${encodeURIComponent(icao)}/${direction}`));
}

export function fetchPipelineStatus(signal?: AbortSignal) {
  return request<PipelineStatus>(requestUrl("/api/pipeline/status"), signal);
}

export async function inspectOperation(operation: string, input: unknown): Promise<unknown> {
  return request(inspectUrl(operation, input));
}

export function inspectUrl(operation: string, input: unknown) {
  if (!Object.prototype.hasOwnProperty.call(operations, operation)) throw new Error("Unsupported inspector operation");
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("Enter a JSON object with query parameters");
  }
  const parameters: Parameters = Object.create(null);
  const isScalar = (value: unknown): value is Parameter =>
    typeof value === "string" || typeof value === "number" || typeof value === "boolean";
  for (const [key, value] of Object.entries(input)) {
    if (!isScalar(value) && !(Array.isArray(value) && value.every(isScalar))) {
      throw new Error(`Invalid value for ${key}`);
    }
    parameters[key] = value;
  }
  const path = operations[operation as keyof typeof operations].path.replace(/\{(icao24|icao)\}/g, (_, key: string) => {
    const value = parameters[key];
    if (typeof value !== "string" || !/^[a-zA-Z0-9-]+$/.test(value)) {
      throw new Error(`A valid ${key} is required for this operation`);
    }
    delete parameters[key];
    return encodeURIComponent(value);
  });
  return requestUrl(path, parameters);
}
