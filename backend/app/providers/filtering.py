from __future__ import annotations

from typing import Any


def apply_local_filters(states: list[dict[str, Any]], query: Any) -> list[dict[str, Any]]:
    """Filter provider results locally for fields OpenSky does not query server-side."""
    filtered = []
    for state in states:
        callsign = (state.get("callsign") or "").strip().lower()
        country = (state.get("origin_country") or "").lower()
        altitude = state.get("baro_altitude")
        speed = state.get("velocity")
        if query.callsign and query.callsign.strip().lower() not in callsign:
            continue
        if query.lamin is not None:
            latitude, longitude = state.get("latitude"), state.get("longitude")
            if latitude is None or longitude is None or not (
                query.lamin <= latitude <= query.lamax and query.lomin <= longitude <= query.lomax
            ):
                continue
        if query.origin_country and query.origin_country.lower() not in country:
            continue
        if query.min_altitude is not None and (altitude is None or altitude < query.min_altitude):
            continue
        if query.max_altitude is not None and (altitude is None or altitude > query.max_altitude):
            continue
        if query.min_speed is not None and (speed is None or speed < query.min_speed):
            continue
        if query.max_speed is not None and (speed is None or speed > query.max_speed):
            continue
        if query.on_ground is not None and state.get("on_ground") is not query.on_ground:
            continue
        if query.category is not None and state.get("category") != query.category:
            continue
        if query.position_source is not None and state.get("position_source") != query.position_source:
            continue
        filtered.append(state)
    return filtered
