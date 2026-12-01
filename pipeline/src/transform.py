from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

import pandas as pd


STATE_FIELDS = [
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
]


@dataclass(frozen=True)
class TransformationResult:
    clean: pd.DataFrame
    rejected: pd.DataFrame


def transform_states(payload: dict[str, Any], run_id: str, source: str) -> TransformationResult:
    rows = []
    rejected = []
    observation_time = payload.get("time")
    ingestion_time = pd.Timestamp.now(tz="UTC")

    for index, vector in enumerate(payload.get("states") or []):
        if not isinstance(vector, list) or len(vector) < 1:
            rejected.append({"row_number": index, "reason": "state vector is not a list"})
            continue
        values = list(vector[: len(STATE_FIELDS)])
        values.extend([None] * (len(STATE_FIELDS) - len(values)))
        row = dict(zip(STATE_FIELDS, values))
        row["row_number"] = index
        row["source_observation_time"] = observation_time
        row["ingestion_time"] = ingestion_time
        row["run_id"] = run_id
        rows.append(row)

    frame = pd.DataFrame(rows)
    if frame.empty:
        return TransformationResult(_empty_frame(), pd.DataFrame(rejected))

    frame["icao24"] = frame["icao24"].astype("string").str.strip().str.lower()
    frame["callsign"] = frame["callsign"].astype("string").str.strip().replace("", pd.NA)
    for column in ["time_position", "last_contact", "source_observation_time"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame[f"{column}_utc"] = pd.to_datetime(frame[column], unit="s", utc=True, errors="coerce")

    numeric_columns = [
        "longitude",
        "latitude",
        "baro_altitude",
        "velocity",
        "true_track",
        "vertical_rate",
        "geo_altitude",
        "category",
    ]
    for column in numeric_columns:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")

    invalid_coordinates = (
        frame["latitude"].notna()
        & ((frame["latitude"] < -90) | (frame["latitude"] > 90))
    ) | (
        frame["longitude"].notna()
        & ((frame["longitude"] < -180) | (frame["longitude"] > 180))
    )
    missing_identity = frame["icao24"].isna() | (frame["icao24"] == "<NA>")
    rejected_rows = frame[invalid_coordinates | missing_identity].copy()
    if not rejected_rows.empty:
        rejected_rows["reason"] = "invalid coordinates or missing icao24"
        rejected.extend(rejected_rows.to_dict(orient="records"))
    frame = frame[~(invalid_coordinates | missing_identity)].copy()

    frame["speed_kmh"] = frame["velocity"] * 3.6
    frame["speed_knots"] = frame["velocity"] * 1.943844
    frame["altitude_feet"] = frame["baro_altitude"] * 3.28084
    frame["movement_status"] = frame.apply(_movement_status, axis=1)
    frame["observation_date"] = frame["source_observation_time_utc"].dt.date
    frame["observation_hour"] = frame["source_observation_time_utc"].dt.hour
    frame["observation_id"] = frame.apply(_observation_id, axis=1)
    frame = frame.drop_duplicates(subset=["observation_id"], keep="first")
    return TransformationResult(frame.reset_index(drop=True), pd.DataFrame(rejected))


def _movement_status(row: pd.Series) -> str:
    if row.get("on_ground") is True:
        return "ground"
    vertical_rate = row.get("vertical_rate")
    if pd.notna(vertical_rate) and vertical_rate > 0.5:
        return "climbing"
    if pd.notna(vertical_rate) and vertical_rate < -0.5:
        return "descending"
    return "level"


def _observation_id(row: pd.Series) -> str:
    value = f"{row['icao24']}|{row['source_observation_time']}|{row['run_id']}"
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame(
        columns=STATE_FIELDS
        + [
            "row_number",
            "source_observation_time",
            "ingestion_time",
            "run_id",
            "speed_kmh",
            "speed_knots",
            "altitude_feet",
            "movement_status",
            "observation_date",
            "observation_hour",
            "observation_id",
        ]
    )
