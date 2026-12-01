from __future__ import annotations

from typing import Any

import pandas as pd


def summarize_pipeline(frame: pd.DataFrame, rejected_count: int = 0) -> dict[str, Any]:
    return {
        "transformed_count": int(len(frame)),
        "rejected_count": int(rejected_count),
        "unique_aircraft": int(frame["icao24"].nunique()) if "icao24" in frame else 0,
        "airborne_count": int((~frame["on_ground"].fillna(False)).sum()) if "on_ground" in frame else 0,
        "ground_count": int(frame["on_ground"].fillna(False).sum()) if "on_ground" in frame else 0,
        "missing_coordinates": int(frame[["latitude", "longitude"]].isna().any(axis=1).sum()) if {"latitude", "longitude"}.issubset(frame.columns) else 0,
    }
