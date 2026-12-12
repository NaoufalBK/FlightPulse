"""Monthly decision support from deduplicated Silver flight records."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


def _features(history: np.ndarray) -> list[float]:
    return [history[-1], history[-7], history[-7:].mean()]


def predict_day(history: np.ndarray) -> int:
    """Ridge regression on lag 1, lag 7 and the preceding weekly mean."""
    x = np.array([_features(history[:i]) for i in range(7, len(history))])
    y = history[7:]
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale == 0] = 1
    standardized = (x - center) / scale
    weights = np.linalg.solve(
        standardized.T @ standardized + np.eye(x.shape[1]),
        standardized.T @ (y - y.mean()),
    )
    estimate = y.mean() + ((_features(history) - center) / scale) @ weights
    return max(0, round(float(estimate)))


def forecast(daily: pd.DataFrame) -> dict | None:
    """Expanding-window, one-day-ahead evaluation. Never fill gaps as zero demand."""
    dates = pd.DatetimeIndex(daily["date"])
    if len(dates) < 28 or not dates.equals(pd.date_range(dates[0], dates[-1])):
        return None
    counts = daily["flights"].to_numpy(dtype=float)
    results = []
    for i in range(21, len(counts)):
        results.append({
            "date": dates[i].date().isoformat(),
            "actual": int(counts[i]),
            "ridge": predict_day(counts[:i]),
            "weekly": int(counts[i - 7]),
        })
    errors = pd.DataFrame(results)
    return {
        "date": (dates[-1].date() + timedelta(days=1)).isoformat(),
        "ridge": predict_day(counts),
        "weekly": int(counts[-7]),
        "ridge_mae": float((errors.ridge - errors.actual).abs().mean()),
        "weekly_mae": float((errors.weekly - errors.actual).abs().mean()),
        "backtest": results,
    }


def build_insights(frame: pd.DataFrame) -> tuple[dict, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if frame.empty or frame.flight_id.isna().any() or not frame.flight_id.is_unique:
        raise ValueError("Gold requires one row per non-null flight ID")
    days = frame["lastseen_utc"].dt.strftime("%Y-%m-%d")
    if days.isna().any():
        raise ValueError("Missing UTC date for a flight")
    duration = frame.duration_seconds.where(
        frame.duration_seconds.gt(0) & np.isfinite(frame.duration_seconds)
    ) / 60
    daily = frame.groupby(days.rename("date")).agg(
        flights=("flight_id", "size"), aircraft=("aircraft_uid", "nunique")
    ).reset_index()
    daily["change_pct"] = daily.flights.pct_change().mul(100)
    gaps = pd.to_datetime(daily.date).diff().dt.days.ne(1)
    daily.loc[gaps, "change_pct"] = np.nan

    endpoints = frame[["origin", "destination"]].copy()
    for col in endpoints:
        codes = endpoints[col].astype("string").str.strip().str.upper()
        endpoints[col] = codes.where(codes.str.fullmatch("[A-Z0-9]{4}"))
    airports = pd.concat([
        endpoints.origin.value_counts().rename("departures"),
        endpoints.destination.value_counts().rename("arrivals"),
    ], axis=1).fillna(0).astype("int64").rename_axis("airport").reset_index()
    airports["movements"] = airports.departures + airports.arrivals
    airports["net_arrivals"] = airports.arrivals - airports.departures
    airports = airports.sort_values(["movements", "airport"], ascending=[False, True])

    pairs = endpoints.dropna()
    matched = len(pairs)
    pairs = pairs[pairs.origin != pairs.destination]
    routes = pairs.groupby(["origin", "destination"]).size().reset_index(name="flights")
    routes = routes.sort_values(["flights", "origin", "destination"], ascending=[False, True, True])
    if daily.flights.sum() != len(frame) or airports.movements.sum() != endpoints.count().sum():
        raise ValueError("Daily flights or airport movements failed reconciliation")
    if routes.flights.sum() != len(pairs):
        raise ValueError("Route totals failed reconciliation")

    peak = daily.loc[daily.flights.idxmax()]
    metrics = {
        "flights": len(frame),
        "aircraft": int(frame.aircraft_uid.nunique()),
        "daily_average": float(daily.flights.mean()),
        "peak_date": peak.date,
        "peak_flights": int(peak.flights),
        "median_minutes": float(duration.median()) if duration.count() else None,
        "p90_minutes": float(duration.quantile(0.9)) if duration.count() else None,
        "valid_durations": int(duration.count()),
        "airports": len(airports),
        "movements": int(airports.movements.sum()),
        "routes": len(routes),
        "routed_flights": len(pairs),
        "same_airport": matched - len(pairs),
        "missing_endpoint": len(frame) - matched,
        "route_coverage_pct": 100 * len(pairs) / len(frame),
        "top10_route_pct": 100 * int(routes.head(10).flights.sum()) / len(pairs) if len(pairs) else None,
    }
    summary = {
        "metrics": metrics,
        "daily": daily.astype(object).where(daily.notna(), None).to_dict("records"),
        "airports": airports.head(10).to_dict("records"),
        "routes": routes.head(10).to_dict("records"),
        "forecast": forecast(daily),
    }
    return summary, daily, airports, routes


def publish_insights(frame: pd.DataFrame, silver_path: Path, output_dir: Path) -> None:
    """Publish a compact serving snapshot last, bound to the exact Silver file."""
    summary, daily, airports, routes = build_insights(frame)
    month = silver_path.stem.removeprefix("silver_")
    with silver_path.open("rb") as source:
        summary["silver_sha256"] = hashlib.file_digest(source, "sha256").hexdigest()
    summary["month"] = month
    destination = output_dir / month
    destination.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination) as folder:
        stage = Path(folder)
        for name, table in [("network_daily", daily), ("airports", airports), ("routes", routes)]:
            table.to_parquet(stage / f"{name}.parquet", index=False)
        projection = stage / "insights.json"
        projection.write_text(json.dumps(summary, allow_nan=False, indent=2), encoding="utf-8")
        for path in stage.glob("*.parquet"):
            path.replace(destination / path.name)
        projection.replace(destination / projection.name)
