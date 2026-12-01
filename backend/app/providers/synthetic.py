from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


class SyntheticProvider:
    """Deterministic provider for demos and tests; never calls OpenSky."""

    source = "synthetic"

    def __init__(self) -> None:
        self._states = [
            {
                "icao24": "3c6444",
                "callsign": "FPDEMO1",
                "origin_country": "Germany",
                "latitude": 48.8566,
                "longitude": 2.3522,
                "baro_altitude": 9144.0,
                "geo_altitude": 9200.0,
                "velocity": 230.0,
                "true_track": 72.0,
                "vertical_rate": 1.5,
                "on_ground": False,
                "position_source": 0,
                "category": 3,
            },
            {
                "icao24": "3e1bf9",
                "callsign": "FPDEMO2",
                "origin_country": "France",
                "latitude": 50.1109,
                "longitude": 8.6821,
                "baro_altitude": 0.0,
                "geo_altitude": 0.0,
                "velocity": 0.0,
                "true_track": 180.0,
                "vertical_rate": 0.0,
                "on_ground": True,
                "position_source": 0,
                "category": 3,
            },
            {
                "icao24": "4ca123",
                "callsign": "FPDEMO3",
                "origin_country": "United Kingdom",
                "latitude": 51.5074,
                "longitude": -0.1278,
                "baro_altitude": 6096.0,
                "geo_altitude": 6150.0,
                "velocity": 190.0,
                "true_track": 250.0,
                "vertical_rate": -2.0,
                "on_ground": False,
                "position_source": 0,
                "category": 4,
            },
        ]

    def states(self, query: Any) -> dict[str, Any]:
        now = int(datetime.now(timezone.utc).timestamp())
        states = []
        for state in self._states:
            if query.icao24 and state["icao24"] not in query.icao24:
                continue
            if query.lamin is not None and not (
                query.lamin <= state["latitude"] <= query.lamax
                and query.lomin <= state["longitude"] <= query.lomax
            ):
                continue
            states.append(
                {
                    **state,
                    "time_position": now,
                    "last_contact": now,
                    "observation_time": now,
                    "ingestion_time": datetime.now(timezone.utc),
                    "source": self.source,
                }
            )
        return {"source": self.source, "observation_time": now, "states": states, "quota": {}}

    def own_states(self, query: Any) -> dict[str, Any]:
        return self.states(query)

    def flights(self, operation: str = "all", **filters: Any) -> list[dict[str, Any]]:
        airport = filters.get("airport")
        if operation == "aircraft" and filters.get("icao24") != "3c6444":
            return []
        if (operation == "arrival" and airport != "LFPG") or (operation == "departure" and airport != "EDDF"):
            return []
        if filters.get("begin") is not None and not (
            filters["begin"] <= 1700000000 and 1700003600 <= filters["end"]
        ):
            return []
        return [
            {
                "icao24": "3c6444",
                "first_seen": 1700000000,
                "last_seen": 1700003600,
                "callsign": "FPDEMO1",
                "est_departure_airport": "EDDF",
                "est_arrival_airport": "LFPG",
            }
        ]

    def track(self, icao24: str, **_: Any) -> list[dict[str, Any]]:
        if icao24 != "3c6444":
            return []
        return [
            {"time": 1700000000, "latitude": 50.11, "longitude": 8.68, "baro_altitude": 0},
            {"time": 1700001800, "latitude": 49.50, "longitude": 6.80, "baro_altitude": 4500},
            {"time": 1700003600, "latitude": 48.85, "longitude": 2.35, "baro_altitude": 9144},
        ]
