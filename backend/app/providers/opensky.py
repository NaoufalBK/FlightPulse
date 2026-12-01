from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from flightpulse.opensky import OpenSkyClient, TokenManager


STATE_FIELDS = (
    "icao24",
    "callsign",
    "origin_country",
    "time_position",
    "last_contact",
    "longitude",
    "latitude",
    "baro_altitude",
    "on_ground",
    "velocity",
    "true_track",
    "vertical_rate",
    "sensors",
    "geo_altitude",
    "squawk",
    "spi",
    "position_source",
    "category",
)


def state_vector_to_dict(vector: list[Any], observation_time: int | None) -> dict[str, Any]:
    values = list(vector[: len(STATE_FIELDS)])
    values.extend([None] * (len(STATE_FIELDS) - len(values)))
    state = dict(zip(STATE_FIELDS, values))
    if state["callsign"]:
        state["callsign"] = state["callsign"].strip() or None
    state["observation_time"] = observation_time
    state["ingestion_time"] = datetime.now(timezone.utc)
    state["source"] = "opensky"
    return state


def flight_to_dict(record: dict[str, Any]) -> dict[str, Any]:
    """Normalize OpenSky camelCase flight records for the API boundary."""
    return {
        **record,
        "icao24": record.get("icao24"),
        "first_seen": record.get("firstSeen", record.get("first_seen")),
        "last_seen": record.get("lastSeen", record.get("last_seen")),
        "callsign": (record.get("callsign") or "").strip() or None,
        "est_departure_airport": record.get("estDepartureAirport", record.get("est_departure_airport")),
        "est_arrival_airport": record.get("estArrivalAirport", record.get("est_arrival_airport")),
    }


def track_point_to_dict(point: Any) -> dict[str, Any]:
    """Convert an OpenSky indexed track point into named values."""
    if isinstance(point, dict):
        return point
    values = list(point or [])
    values.extend([None] * (6 - len(values)))
    return {
        "time": values[0],
        "latitude": values[1],
        "longitude": values[2],
        "baro_altitude": values[3],
        "true_track": values[4],
        "on_ground": values[5],
    }


class OpenSkyProvider:
    source = "opensky"

    def __init__(self) -> None:
        timeout = float(os.getenv("FLIGHTPULSE_REQUEST_TIMEOUT_SECONDS", "10"))
        retries = int(os.getenv("FLIGHTPULSE_MAX_RETRIES", "3"))
        self.client = OpenSkyClient(TokenManager.from_environment(), timeout=timeout, max_retries=retries)

    def states(self, query: Any) -> dict[str, Any]:
        payload = self.client.states_all(
            timestamp=query.timestamp,
            icao24=query.icao24 or None,
            lamin=query.lamin,
            lomin=query.lomin,
            lamax=query.lamax,
            lomax=query.lomax,
            extended=query.extended,
        )
        observation_time = payload.get("time")
        states = [state_vector_to_dict(row, observation_time) for row in (payload.get("states") or [])]
        return {
            "source": self.source,
            "observation_time": observation_time,
            "states": states,
            "quota": self.client.last_quota,
        }

    def own_states(self, query: Any) -> dict[str, Any]:
        payload = self.client.states_own(
            timestamp=query.timestamp,
            icao24=query.icao24 or None,
            serials=None,
        )
        observation_time = payload.get("time")
        return {
            "source": self.source,
            "observation_time": observation_time,
            "states": [state_vector_to_dict(row, observation_time) for row in (payload.get("states") or [])],
            "quota": self.client.last_quota,
        }

    def flights(self, operation: str = "all", **kwargs: Any) -> list[dict[str, Any]]:
        begin, end = kwargs["begin"], kwargs["end"]
        if operation == "arrival":
            records = self.client.flights_arrival(kwargs["airport"], begin, end)
        elif operation == "departure":
            records = self.client.flights_departure(kwargs["airport"], begin, end)
        elif operation == "aircraft":
            records = self.client.flights_aircraft(kwargs["icao24"], begin, end)
        else:
            records = self.client.flights_all(begin, end)
        return [flight_to_dict(record) for record in records]

    def track(self, icao24: str, timestamp: int | None = None) -> list[dict[str, Any]]:
        payload = self.client.track(icao24, timestamp)
        return [track_point_to_dict(point) for point in payload.get("path", [])]
