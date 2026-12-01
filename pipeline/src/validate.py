from __future__ import annotations

from typing import Any

import pandas as pd


def validate_raw_response(payload: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["response must be a JSON object"]
    if "states" not in payload:
        errors.append("response is missing states")
    elif payload["states"] is not None and not isinstance(payload["states"], list):
        errors.append("states must be a list or null")
    if "time" in payload and not isinstance(payload["time"], int):
        errors.append("time must be an integer")
    return errors


def validate_clean_data(frame: pd.DataFrame) -> list[str]:
    errors: list[str] = []
    required = {"icao24", "observation_id", "source_observation_time"}
    missing = required.difference(frame.columns)
    if missing:
        errors.append(f"missing required columns: {sorted(missing)}")
    if "latitude" in frame and not frame["latitude"].dropna().between(-90, 90).all():
        errors.append("latitude contains invalid values")
    if "longitude" in frame and not frame["longitude"].dropna().between(-180, 180).all():
        errors.append("longitude contains invalid values")
    return errors
