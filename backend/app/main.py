from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path as PathParam, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import requests

from .config import settings
from .cache import TTLCache
from .providers.factory import get_provider
from .providers.filtering import apply_local_filters
from .providers import HistoricalDataUnavailable
from flightpulse.opensky import OpenSkyRateLimitError
from .schemas import AIRCRAFT_ID_PATTERN, MAX_EPOCH, AircraftState, FlightRecord, StateQuery, StatesResponse, TrackResponse


app = FastAPI(
    title="FlightPulse API",
    version="0.1.0",
    description="Aviation data exploration API with explicit demo and live modes.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)
state_cache = TTLCache[dict](ttl_seconds=15, max_entries=24)
AircraftId = Annotated[str, PathParam(pattern=AIRCRAFT_ID_PATTERN)]
AirportId = Annotated[str, PathParam(pattern=r"^[a-zA-Z0-9]{4}$")]


def _airport_code(code: str) -> str:
    if settings.data_mode != "historical" and not code.isalpha():
        raise HTTPException(status_code=422, detail="Use a four-letter ICAO airport code")
    return code.upper()


def _states_payload(query: StateQuery, *, own: bool = False) -> dict:
    provider = get_provider()
    upstream_query = query
    if settings.data_mode == "live":
        if any(len(identifier) != 6 for identifier in query.icao24):
            raise HTTPException(status_code=422, detail="OpenSky requires six-character ICAO addresses")
        upstream_query = StateQuery(**query.model_dump(include={
            "timestamp", "icao24", "lamin", "lomin", "lamax", "lomax", "extended"
        }))
    fetch = provider.own_states if own else provider.states
    return state_cache.get_or_set(f"{own}:{upstream_query.model_dump_json()}", lambda: fetch(upstream_query))


@app.exception_handler(OpenSkyRateLimitError)
def rate_limit_handler(_, error: OpenSkyRateLimitError) -> JSONResponse:
    headers = {"Retry-After": error.retry_after} if error.retry_after else {}
    return JSONResponse(status_code=429, content={"detail": str(error)}, headers=headers)


@app.exception_handler(requests.RequestException)
def upstream_error_handler(_, error: requests.RequestException) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": f"Upstream provider request failed: {error.__class__.__name__}"})


@app.exception_handler(HistoricalDataUnavailable)
def data_not_ready_handler(_, error: HistoricalDataUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Historical data is unavailable. Check the Silver export."})


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "data_mode": settings.data_mode}


@app.get("/api/ready")
def ready() -> dict[str, str]:
    if settings.data_mode == "historical":
        get_provider().check_ready()
    return health()


@app.get("/api/capabilities")
def capabilities() -> dict[str, object]:
    return {
        "data_mode": settings.data_mode,
        "supported_operations": [
            "states",
            "own-states",
            "aircraft-flights",
            "aircraft-track",
            "airport-arrivals",
            "airport-departures",
        ],
        "live_access": settings.data_mode == "live",
    }


@app.get("/api/aircraft/states", response_model=StatesResponse)
def aircraft_states(query: StateQuery = Query()) -> StatesResponse:
    payload = _states_payload(query)
    states = apply_local_filters(payload["states"], query)
    return StatesResponse(
        source=payload["source"],
        observation_time=payload.get("observation_time"),
        states=states,
        returned_count=len(states),
        quota=payload.get("quota", {}),
    )


@app.get("/api/aircraft/own-states", response_model=StatesResponse)
def own_states(query: StateQuery = Query()) -> StatesResponse:
    payload = _states_payload(query, own=True)
    states = apply_local_filters(payload["states"], query)
    return StatesResponse(
        source=payload["source"],
        observation_time=payload.get("observation_time"),
        states=states,
        returned_count=len(states),
        quota=payload.get("quota", {}),
    )


@app.get("/api/aircraft/{icao24}", response_model=AircraftState)
def aircraft(icao24: AircraftId) -> AircraftState:
    query = StateQuery(icao24=[icao24])
    payload = _states_payload(query)
    if not payload["states"]:
        raise HTTPException(status_code=404, detail="Aircraft not found in the selected data")
    return payload["states"][0]


@app.get("/api/aircraft/{icao24}/flights", response_model=list[FlightRecord])
def aircraft_flights(icao24: AircraftId, begin: int | None = None, end: int | None = None) -> list[FlightRecord]:
    begin, end = _bounded_interval(begin, end)
    return [FlightRecord(**flight) for flight in get_provider().flights(operation="aircraft", icao24=_aircraft_id(icao24), begin=begin, end=end)]


@app.get("/api/aircraft/{icao24}/track", response_model=TrackResponse)
def aircraft_track(icao24: AircraftId, timestamp: Annotated[int | None, Query(ge=0, le=MAX_EPOCH)] = None) -> TrackResponse:
    provider = get_provider()
    identifier = _aircraft_id(icao24)
    return TrackResponse(
        source=provider.source,
        icao24=identifier,
        path=provider.track(identifier, timestamp=timestamp),
    )


@app.get("/api/flights", response_model=list[FlightRecord])
def flights(begin: int | None = None, end: int | None = None) -> list[FlightRecord]:
    begin, end = _bounded_interval(begin, end)
    return [FlightRecord(**flight) for flight in get_provider().flights(begin=begin, end=end)]


@app.get("/api/airports/{icao}/arrivals", response_model=list[FlightRecord])
def arrivals(icao: AirportId, begin: int | None = None, end: int | None = None) -> list[FlightRecord]:
    begin, end = _bounded_interval(begin, end)
    return [FlightRecord(**flight) for flight in get_provider().flights(operation="arrival", airport=_airport_code(icao), begin=begin, end=end)]


@app.get("/api/airports/{icao}/departures", response_model=list[FlightRecord])
def departures(icao: AirportId, begin: int | None = None, end: int | None = None) -> list[FlightRecord]:
    begin, end = _bounded_interval(begin, end)
    return [FlightRecord(**flight) for flight in get_provider().flights(operation="departure", airport=_airport_code(icao), begin=begin, end=end)]


def _aircraft_id(icao24: str) -> str:
    if settings.data_mode == "live" and len(icao24) != 6:
        raise HTTPException(status_code=422, detail="OpenSky requires a six-character ICAO address")
    return icao24.lower()


def _bounded_interval(begin: int | None, end: int | None) -> tuple[int | None, int | None]:
    now = int(datetime.now(timezone.utc).timestamp())
    if begin is None and end is None:
        return (now - 86400, now) if settings.data_mode == "live" else (None, None)
    if begin is None or end is None:
        raise HTTPException(status_code=422, detail="begin and end must be supplied together")
    if begin < 0 or end <= begin or end > MAX_EPOCH:
        raise HTTPException(status_code=422, detail="Supply valid Unix seconds with end greater than begin")
    if end - begin > 31 * 86400:
        raise HTTPException(status_code=422, detail="time interval must not exceed 31 days")
    return begin, end


@app.get("/api/analytics/overview")
def analytics_overview() -> dict[str, object]:
    payload = _states_payload(StateQuery())
    states = payload["states"]
    airborne = sum(state.get("on_ground") is False for state in states)
    ground = sum(state.get("on_ground") is True for state in states)
    overview = {
        "source": payload["source"],
        "unique_aircraft": len({state["icao24"] for state in states}),
        "observations": len(states),
        "airborne": airborne,
        "ground": ground,
        "unknown": len(states) - airborne - ground,
    }
    if settings.data_mode == "historical":
        overview.update(get_provider().archive_summary)
    return overview


@app.get("/api/analytics/countries")
def analytics_countries() -> list[dict[str, object]]:
    states = _states_payload(StateQuery())["states"]
    counts: dict[str, int] = {}
    for state in states:
        country = state.get("origin_country") or "Unknown"
        counts[country] = counts.get(country, 0) + 1
    return [{"country": country, "observations": count} for country, count in sorted(counts.items(), key=lambda item: -item[1])]


@app.get("/api/analytics/traffic")
def analytics_traffic() -> list[dict[str, object]]:
    overview = analytics_overview()
    return [{"status": status, "count": overview[status]} for status in ("airborne", "ground", "unknown")]


@app.get("/api/analytics/altitudes")
def analytics_altitudes() -> list[dict[str, object]]:
    states = _states_payload(StateQuery())["states"]
    buckets = {"ground": 0, "low": 0, "above_3000m": 0, "unknown": 0}
    for state in states:
        altitude = state.get("baro_altitude")
        if state.get("on_ground") is True:
            buckets["ground"] += 1
        elif altitude is None:
            buckets["unknown"] += 1
        elif altitude < 3000:
            buckets["low"] += 1
        else:
            buckets["above_3000m"] += 1
    return [{"band": band, "observations": count} for band, count in buckets.items()]


@app.get("/api/analytics/speeds")
def analytics_speeds() -> dict[str, float | None]:
    states = _states_payload(StateQuery())["states"]
    speeds = [state["velocity"] for state in states if state.get("velocity") is not None]
    return {"mean_mps": sum(speeds) / len(speeds) if speeds else None, "max_mps": max(speeds) if speeds else None}


@app.get("/api/pipeline/status")
def pipeline_status() -> dict[str, object]:
    historical = settings.data_mode == "historical"
    if historical:
        export = get_provider().export_path().name
        gold_ready = get_provider().insights is not None
    return {
        "configured": historical,
        "gold_ready": gold_ready if historical else False,
        "mode": settings.data_mode,
        "message": f"Serving {export} from the local Silver layer." if historical else "This data mode does not read a Silver export.",
    }


frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (frontend_dist / "index.html").is_file():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
