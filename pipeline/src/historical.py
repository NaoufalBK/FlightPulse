"""Historical OpenSky-derived data connectors and Bronze/Silver/Gold transforms."""

from __future__ import annotations

import hashlib
import calendar
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import requests

from .gold import publish_insights


ZENODO_RECORD_URL = "https://zenodo.org/records/5378074"
DEFAULT_MONTH = "202004"
MONTH_URL = ZENODO_RECORD_URL + "/files/flightlist_{month}01_{end}.csv.gz?download=1"


@dataclass(frozen=True)
class BronzeArtifact:
    path: Path
    month: str
    source_url: str
    bytes_written: int


class ZenodoHistoricalConnector:
    """Enabled-by-default CC-BY monthly flight-list connector."""

    def __init__(self, root: Path, month: str | None = None, timeout: int = 60) -> None:
        self.root = root
        self.month = month or os.getenv("FLIGHTPULSE_HISTORICAL_MONTH", DEFAULT_MONTH)
        self.timeout = timeout

    @property
    def url(self) -> str:
        try:
            parsed = datetime.strptime(self.month, "%Y%m")
        except ValueError as error:
            raise ValueError("month must use YYYYMM format") from error
        end = f"{self.month}{calendar.monthrange(parsed.year, parsed.month)[1]:02d}"
        return MONTH_URL.format(month=self.month, end=end)

    def download(self) -> BronzeArtifact:
        target_dir = self.root / "bronze" / "zenodo"
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / f"flightlist_{self.month}.csv.gz"
        if path.exists() and path.stat().st_size > 0:
            return BronzeArtifact(path, self.month, self.url, path.stat().st_size)
        written = 0
        with TemporaryDirectory(dir=target_dir) as temporary_dir:
            temporary_path = Path(temporary_dir) / path.name
            with requests.get(self.url, stream=True, timeout=self.timeout) as response:
                response.raise_for_status()
                with temporary_path.open("wb") as output:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            output.write(chunk)
                            written += len(chunk)
                expected = response.headers.get("Content-Length")
                if not written or (expected and written != int(expected)):
                    raise ValueError("Historical download was incomplete")
            temporary_path.replace(path)
        metadata = {
            "source": "zenodo",
            "record_url": ZENODO_RECORD_URL,
            "license": "CC-BY-4.0",
            "month": self.month,
            "source_url": self.url,
            "sha256": _sha256(path),
        }
        path.with_suffix(path.suffix + ".json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        return BronzeArtifact(path, self.month, self.url, written)


class OpenSkyHistoricalRestConnector:
    """Historical REST connector intentionally disabled until written authorization."""

    def __init__(self, enabled: bool | None = None) -> None:
        configured = os.getenv("FLIGHTPULSE_OPENSKY_HISTORICAL_REST_ENABLED", "false").lower() == "true"
        self.enabled = configured if enabled is None else enabled

    def fetch(self, *_args, **_kwargs):
        if not self.enabled:
            raise PermissionError("OpenSky historical REST connector is disabled pending authorization")
        raise NotImplementedError("Enable only after authorization and implement the approved REST contract")


def bronze_to_silver(path: Path, output_dir: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, compression="gzip")
    frame.columns = [column.strip().lower() for column in frame.columns]
    required = {"callsign", "aircraft_uid", "origin", "destination", "firstseen", "lastseen", "day"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Historical dataset is missing columns: {sorted(missing)}")
    for column in ("firstseen", "lastseen"):
        numeric = pd.to_numeric(frame[column], errors="coerce")
        parsed = pd.to_datetime(frame[column].where(numeric.isna()), format="mixed", utc=True, errors="coerce")
        parsed = parsed.fillna(pd.to_datetime(numeric, unit="s", utc=True, errors="coerce"))
        frame[f"{column}_utc"] = parsed
    frame["callsign"] = frame["callsign"].astype("string").str.strip().replace("", pd.NA)
    frame["origin"] = frame["origin"].astype("string").str.strip().str.upper()
    frame["destination"] = frame["destination"].astype("string").str.strip().str.upper()
    frame["duration_seconds"] = (frame["lastseen_utc"] - frame["firstseen_utc"]).dt.total_seconds()
    frame["observation_date"] = pd.to_datetime(frame["day"], utc=True, errors="coerce").dt.date
    identities = zip(frame["aircraft_uid"], frame["firstseen_utc"], frame["lastseen_utc"])
    frame["flight_id"] = [
        hashlib.sha256(f"{aircraft}|{first}|{last}".encode()).hexdigest()
        for aircraft, first, last in identities
    ]
    frame = frame.drop_duplicates("flight_id").reset_index(drop=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    month = path.name.removeprefix("flightlist_").removesuffix(".csv.gz")
    _write_parquet(frame, output_dir / f"silver_{month}.parquet")
    return frame


def silver_to_gold(frame: pd.DataFrame, output_dir: Path, silver_path: Path | None = None) -> pd.DataFrame:
    gold = frame.groupby(["observation_date", "origin", "destination"], dropna=False).agg(
        flights=("flight_id", "nunique"),
        unique_aircraft=("aircraft_uid", "nunique"),
        mean_duration_seconds=("duration_seconds", "mean"),
    ).reset_index()
    output_dir.mkdir(parents=True, exist_ok=True)
    if silver_path is not None:
        publish_insights(frame, silver_path, output_dir)
    _write_parquet(gold, output_dir / "traffic_daily.parquet")
    return gold


def _write_parquet(frame: pd.DataFrame, path: Path) -> None:
    with TemporaryDirectory(dir=path.parent) as temporary_dir:
        temporary_path = Path(temporary_dir) / path.name
        frame.to_parquet(temporary_path, index=False)
        temporary_path.replace(path)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
