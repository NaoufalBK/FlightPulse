from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from functools import cached_property
from math import isfinite
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd
from pyarrow import ArrowInvalid

from . import HistoricalDataUnavailable
from .filtering import apply_local_filters


HISTORICAL_COLUMNS = (
    "aircraft_uid", "callsign", "origin", "destination", "firstseen_utc", "lastseen_utc",
    "latitude_1", "longitude_1", "altitude_1", "latitude_2", "longitude_2", "altitude_2",
)


def finite_number(value: Any) -> float | None:
    return float(value) if not pd.isna(value) and isfinite(value) else None


def epoch_seconds(value: Any) -> int | None:
    return None if pd.isna(value) else int(value.timestamp())


class HistoricalProvider:
    """Serve the latest available monthly Silver export."""

    source = "zenodo-historical"
    state_limit = 5000
    flight_limit = 2000

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(__file__).resolve().parents[3]
        self._load_lock = Lock()
        self._cached_frame: pd.DataFrame | None = None

    def export_path(self) -> Path:
        paths = sorted(
            path for path in (self.root / "data" / "silver").glob("silver_[0-9][0-9][0-9][0-9][0-9][0-9].parquet")
            if path.is_file()
        )
        if not paths:
            raise HistoricalDataUnavailable("No Silver historical export is available.")
        return paths[-1]

    def _frame(self) -> pd.DataFrame:
        with self._load_lock:
            if self._cached_frame is not None:
                return self._cached_frame
            try:
                self._cached_frame = pd.read_parquet(self.export_path(), columns=list(HISTORICAL_COLUMNS))
            except (OSError, ArrowInvalid) as error:
                raise HistoricalDataUnavailable("The Silver export could not be read.") from error
        return self._cached_frame

    def check_ready(self) -> None:
        self._frame()

    @cached_property
    def insights(self) -> dict[str, Any] | None:
        silver = self.export_path()
        month = silver.stem.removeprefix("silver_")
        path = self.root / "data" / "gold" / month / "insights.json"
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            with silver.open("rb") as source:
                checksum = hashlib.file_digest(source, "sha256").hexdigest()
            if report["silver_sha256"] != checksum or report["month"] != month:
                return None
            if not all(isinstance(report[key], list) for key in ("daily", "routes", "airports")):
                return None
            if report["forecast"] is not None and not isinstance(report["forecast"]["backtest"], list):
                return None
            if report["metrics"]["flights"] != len(self._frame()):
                return None
            if sum(day["flights"] for day in report["daily"]) != len(self._frame()):
                return None
            return report
        except (OSError, ValueError, KeyError, TypeError):
            return None

    @cached_property
    def archive_summary(self) -> dict[str, Any]:
        frame = self._frame()
        if self.insights is not None:
            return {
                "archive_flights": self.insights["metrics"]["flights"],
                "archive_aircraft": self.insights["metrics"]["aircraft"],
                "archive_month": self.insights["month"],
                "daily_traffic": [
                    {"date": day["date"], "flights": day["flights"]} for day in self.insights["daily"]
                ],
                "gold": self.insights,
            }
        days = frame["lastseen_utc"].dt.strftime("%Y-%m-%d").value_counts().sort_index()
        return {
            "archive_flights": len(frame),
            "archive_aircraft": int(frame["aircraft_uid"].nunique()),
            "archive_month": self.export_path().stem.removeprefix("silver_"),
            "daily_traffic": [{"date": date, "flights": int(count)} for date, count in days.items()],
        }

    def states(self, query: Any) -> dict[str, Any]:
        frame = self._frame()
        if query.icao24:
            frame = frame[frame["aircraft_uid"].astype("string").str.lower().isin(query.icao24)]
        if query.callsign:
            callsigns = frame["callsign"].astype("string").str.strip()
            frame = frame[callsigns.str.contains(query.callsign.strip(), case=False, regex=False, na=False)]
        if query.timestamp is not None:
            frame = frame[frame["firstseen_utc"] == pd.Timestamp(query.timestamp, unit="s", tz="UTC")]
        if query.lamin is not None:
            frame = frame[
                frame["latitude_1"].between(query.lamin, query.lamax)
                & frame["longitude_1"].between(query.lomin, query.lomax)
            ]
        frame = frame[
            frame["aircraft_uid"].notna()
            & frame["latitude_1"].between(-90, 90)
            & frame["longitude_1"].between(-180, 180)
        ]
        if query.min_altitude is not None:
            frame = frame[frame["altitude_1"] >= query.min_altitude]
        if query.max_altitude is not None:
            frame = frame[frame["altitude_1"] <= query.max_altitude]
        if len(frame) > self.state_limit:
            frame = frame.iloc[[index * len(frame) // self.state_limit for index in range(self.state_limit)]]
        now = datetime.now(timezone.utc)
        rows = [
            {
                "icao24": str(row.aircraft_uid),
                "callsign": None if pd.isna(row.callsign) else str(row.callsign),
                "latitude": float(row.latitude_1),
                "longitude": float(row.longitude_1),
                "baro_altitude": finite_number(row.altitude_1),
                "on_ground": False,
                "time_position": epoch_seconds(row.firstseen_utc),
                "observation_time": epoch_seconds(row.firstseen_utc),
                "ingestion_time": now,
                "source": self.source,
            }
            for row in frame.itertuples(index=False)
        ]
        return {"source": self.source, "states": apply_local_filters(rows, query), "quota": {}}

    def own_states(self, query: Any) -> dict[str, Any]:
        return self.states(query)

    def flights(self, operation: str = "all", **kwargs: Any) -> list[dict[str, Any]]:
        frame = self._frame()
        frame = frame[frame["aircraft_uid"].notna()]
        if operation == "aircraft":
            frame = frame[frame["aircraft_uid"].astype("string").str.lower() == kwargs["icao24"]]
        elif operation in {"arrival", "departure"}:
            column = "destination" if operation == "arrival" else "origin"
            frame = frame[frame[column].astype("string") == kwargs["airport"]]
        if kwargs.get("begin") is not None:
            column = "lastseen_utc" if operation == "arrival" else "firstseen_utc"
            begin, end = (pd.Timestamp(kwargs[key], unit="s", tz="UTC") for key in ("begin", "end"))
            frame = frame[frame[column].between(begin, end, inclusive="left")]

        return [
            {
                "icao24": str(row.aircraft_uid),
                "first_seen": epoch_seconds(row.firstseen_utc),
                "last_seen": epoch_seconds(row.lastseen_utc),
                "callsign": None if pd.isna(row.callsign) else row.callsign,
                "est_departure_airport": None if pd.isna(row.origin) else row.origin,
                "est_arrival_airport": None if pd.isna(row.destination) else row.destination,
            }
            for row in frame.head(self.flight_limit).itertuples(index=False)
        ]

    def track(self, icao24: str, timestamp: int | None = None) -> list[dict[str, Any]]:
        frame = self._frame()
        frame = frame[frame["aircraft_uid"].astype("string").str.lower() == icao24]
        if timestamp is not None:
            instant = pd.Timestamp(timestamp, unit="s", tz="UTC")
            frame = frame[(frame["firstseen_utc"] <= instant) & (frame["lastseen_utc"] >= instant)]
        points = []
        for row in frame.head(self.flight_limit).itertuples(index=False):
            for time, latitude, longitude, altitude in (
                (row.firstseen_utc, row.latitude_1, row.longitude_1, row.altitude_1),
                (row.lastseen_utc, row.latitude_2, row.longitude_2, row.altitude_2),
            ):
                if pd.isna(time) or not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                    continue
                points.append({
                    "time": epoch_seconds(time),
                    "latitude": float(latitude),
                    "longitude": float(longitude),
                    "baro_altitude": finite_number(altitude),
                })
        return sorted(points, key=lambda point: point["time"])
