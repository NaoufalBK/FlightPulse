"""Check the published April 2020 figures against a local ETL run, without network access."""

import hashlib
import json
from pathlib import Path

import pandas as pd

from scripts.package_vercel_archive import APRIL_2020_SHA256


ROOT = Path(__file__).resolve().parents[1]


def verify(root: Path) -> None:
    data = root / "data"
    with (data / "bronze/zenodo/flightlist_202004.csv.gz").open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != APRIL_2020_SHA256:
            raise ValueError("Unexpected April source checksum")
    folder = data / "gold/202004"
    report = json.loads((folder / "insights.json").read_text(encoding="utf-8"))
    silver = data / "silver/silver_202004.parquet"
    with silver.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != report["silver_sha256"]:
            raise ValueError("The Gold report belongs to a different Silver export")
    flights = pd.read_parquet(silver, columns=["flight_id", "aircraft_uid", "duration_seconds"])
    daily = pd.read_parquet(folder / "network_daily.parquet")
    airports = pd.read_parquet(folder / "airports.parquet")
    routes = pd.read_parquet(folder / "routes.parquet")
    metrics = report["metrics"]
    if not (len(flights) == flights.flight_id.nunique() == daily.flights.sum() == metrics["flights"]):
        raise ValueError("Flight totals do not reconcile")
    if not (airports.arrivals + airports.departures).equals(airports.movements):
        raise ValueError("Airport movements do not reconcile")
    if routes.flights.sum() + metrics["missing_endpoint"] + metrics["same_airport"] != len(flights):
        raise ValueError("Route coverage does not reconcile")
    for name, table in (("airports", airports), ("routes", routes)):
        if report[name] != table.head(10).to_dict("records"):
            raise ValueError(f"{name} ranking differs from the published snapshot")

    peak = daily.loc[daily.flights.idxmax()]
    trough = daily.loc[daily.flights.idxmin()]
    hub = airports.iloc[0]
    pair = routes.iloc[0]
    minutes = flights.duration_seconds / 60
    minutes = minutes[minutes.gt(0) & minutes.lt(float("inf"))]
    observed = {
        "Flights": f"{len(flights):,}",
        "Active aircraft": f"{flights.aircraft_uid.nunique():,}",
        "Mean daily flights": f"{daily.flights.mean():,.1f}",
        "Peak day": f"{peak.flights:,} on Apr {int(peak.date[-2:])}",
        "Lowest day": f"{trough.flights:,} on Apr {int(trough.date[-2:])}",
        "Daily active aircraft": f"{peak.aircraft:,} on Apr {int(peak.date[-2:])}",
        "Day-over-day change": f"{trough.change_pct:.2f}% on Apr {int(trough.date[-2:])}".replace("-", "−"),
        "Valid durations": f"{len(minutes):,}",
        "Median / P90 duration": f"{minutes.median():.1f} / {minutes.quantile(0.9):.1f} min",
        "Airport codes": f"{len(airports):,}",
        "Departures / arrivals": f"{airports.departures.sum():,} / {airports.arrivals.sum():,}",
        "Airport movements": f"{airports.movements.sum():,}",
        "Busiest airport": f"{hub.airport} · {hub.movements:,}",
        "Net arrivals": f"{hub.net_arrivals:+,} at {hub.airport}",
        "Flights with a missing or invalid endpoint": f"{metrics['missing_endpoint']:,}",
        "Same-airport flights": f"{metrics['same_airport']:,}",
        "Flights eligible for route analysis": f"{routes.flights.sum():,} ({routes.flights.sum()/len(flights):.2%})",
        "Directional routes": f"{len(routes):,}",
        "Most observed route": f"{pair.origin} → {pair.destination} · {pair.flights:,}",
        "Top ten route share": f"{routes.flights.head(10).sum()/routes.flights.sum():.2%}",
    }
    readme = (root / "README.md").read_text(encoding="utf-8")
    errors = [name for name, value in observed.items() if f"| {name} | {value} |" not in readme]
    outlook = report["forecast"]
    scores = pd.DataFrame(outlook["backtest"]).set_index("date")
    actuals = daily.set_index("date").flights
    if not scores.actual.equals(actuals.loc[scores.index]):
        raise ValueError("Backtest actuals do not match daily counts")
    for key, label in [("ridge", "Ridge regression"), ("weekly", "Same weekday last week")]:
        mae = (scores[key] - scores.actual).abs().mean()
        line = f"| {label} | {mae:,.0f} flights/day | {outlook[key]:,} flights |"
        if mae != outlook[key + "_mae"] or line not in readme.replace("**", ""):
            errors.append(label)
    if errors:
        raise ValueError("Check README results for " + ", ".join(errors))
    print(f"Verified {len(observed)} KPI rows and both forecast rows against local April 2020 exports.")


if __name__ == "__main__":
    verify(ROOT)
