import os
from dataclasses import replace

import pandas as pd
import pytest

os.environ["FLIGHTPULSE_DATA_MODE"] = "demo"

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app import main
from pipeline.src.gold import publish_insights
from scripts import run_historical_etl
from backend.app.cache import TTLCache
from backend.app.providers.historical import HistoricalProvider


client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["data_mode"] == "demo"


def test_synthetic_states() -> None:
    response = client.get("/api/aircraft/states")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "synthetic"
    assert payload["returned_count"] == 3


def test_invalid_icao24() -> None:
    response = client.get("/api/aircraft/states", params={"icao24": "not-hex"})
    assert response.status_code == 422


def test_own_states_demo() -> None:
    response = client.get("/api/aircraft/own-states")
    assert response.status_code == 200
    assert response.json()["source"] == "synthetic"


def test_local_callsign_filter() -> None:
    response = client.get("/api/aircraft/states", params={"callsign": "demo2"})
    assert response.status_code == 200
    assert [state["icao24"] for state in response.json()["states"]] == ["3e1bf9"]


def test_analytics_routes() -> None:
    assert client.get("/api/analytics/traffic").status_code == 200
    assert client.get("/api/analytics/countries").status_code == 200
    assert client.get("/api/analytics/altitudes").status_code == 200
    assert client.get("/api/analytics/speeds").status_code == 200


def test_invalid_path_and_synthetic_airport() -> None:
    assert client.get("/api/aircraft/not-an-id").status_code == 422
    assert client.get("/api/airports/lfpg/arrivals").json()[0]["callsign"] == "FPDEMO1"
    assert client.get("/api/airports/eddf/arrivals").json() == []
    assert client.get("/api/airports/lfpg/arrivals", params={"begin": 1, "end": 2}).json() == []


@pytest.fixture
def history(tmp_path, monkeypatch):
    provider = HistoricalProvider(tmp_path)
    monkeypatch.setattr(main, "settings", replace(main.settings, data_mode="historical"))
    monkeypatch.setattr(main, "get_provider", lambda: provider)
    monkeypatch.setattr(main, "state_cache", TTLCache())
    return provider


def test_archive_readiness_rejects_missing_and_invalid_exports(history) -> None:
    assert client.get("/api/ready").status_code == 503
    folder = history.root / "data" / "silver"
    folder.mkdir(parents=True)
    (folder / "silver_202004.parquet").write_text("invalid", encoding="utf-8")
    assert client.get("/api/ready").status_code == 503


def test_historical_aircraft_filter_and_history(history) -> None:
    aircraft_id = "22bb33cc-1234-4321-9876-123456789abc"
    folder = history.root / "data" / "silver"
    folder.mkdir(parents=True)
    pd.DataFrame([{
        "aircraft_uid": aircraft_id,
        "callsign": "AFR123",
        "origin": None,
        "destination": "LFPG",
        "firstseen_utc": pd.Timestamp(1587000000, unit="s", tz="UTC"),
        "lastseen_utc": pd.Timestamp(1587003600, unit="s", tz="UTC"),
        "latitude_1": 48.8,
        "longitude_1": 2.3,
        "altitude_1": float("nan"),
        "latitude_2": 49.0,
        "longitude_2": 2.5,
        "altitude_2": 600,
    }]).to_parquet(folder / "silver_202004.parquet")

    assert client.get("/api/ready").status_code == 200
    overview = client.get("/api/analytics/overview").json()
    assert "gold" not in overview
    assert overview["archive_month"] == "202004"
    assert overview["archive_flights"] == overview["archive_aircraft"] == 1
    assert overview["daily_traffic"] == [{"date": "2020-04-16", "flights": 1}]
    states = client.get("/api/aircraft/states", params={"callsign": "afr", "icao24": aircraft_id}).json()
    assert states["observation_time"] is None
    assert states["states"][0]["observation_time"] == 1587000000
    assert states["states"][0]["baro_altitude"] is None
    assert client.get(f"/api/aircraft/{aircraft_id}").status_code == 200
    flights = client.get(f"/api/aircraft/{aircraft_id}/flights").json()
    assert flights[0]["first_seen"] == 1587000000
    assert flights[0]["est_departure_airport"] is None
    assert client.get("/api/airports/lfpg/arrivals", params={"begin": 1587003500, "end": 1587003700}).json() == flights
    assert client.get("/api/airports/lfpg/arrivals", params={"begin": 1587000000, "end": 1587001000}).json() == []
    track = client.get(f"/api/aircraft/{aircraft_id}/track").json()
    assert [point["time"] for point in track["path"]] == [1587000000, 1587003600]


def test_gold_snapshot_must_match_served_silver(history, monkeypatch):
    folder = history.root / "data" / "silver"
    folder.mkdir(parents=True)
    path = folder / "silver_202004.parquet"
    frame = pd.DataFrame([{
        "flight_id": "one", "aircraft_uid": "22bb33cc-1234-4321-9876-123456789abc",
        "callsign": "TEST", "origin": "K1A2", "destination": "LFPG",
        "firstseen_utc": pd.Timestamp("2020-04-02T00:00Z"),
        "lastseen_utc": pd.Timestamp("2020-04-02T01:00Z"), "duration_seconds": 3600,
        "latitude_1": 47, "longitude_1": 2, "altitude_1": 1000,
        "latitude_2": 49, "longitude_2": 3, "altitude_2": 1200,
    }])
    frame.to_parquet(path, index=False)
    publish_insights(frame, path, folder.parent / "gold")
    assert client.get("/api/pipeline/status").json()["gold_ready"] is True
    gold = client.get("/api/analytics/overview").json()["gold"]
    assert gold["metrics"]["movements"] == 2
    assert gold["routes"] == [{"origin": "K1A2", "destination": "LFPG", "flights": 1}]
    assert len(client.get("/api/airports/k1a2/departures").json()) == 1

    frame.assign(origin="KLAX").to_parquet(path, index=False)
    fresh = HistoricalProvider(history.root)
    monkeypatch.setattr(main, "get_provider", lambda: fresh)
    assert client.get("/api/pipeline/status").json()["gold_ready"] is False
    assert "gold" not in client.get("/api/analytics/overview").json()
    (folder.parent / "gold" / "202004" / "insights.json").write_text("{", encoding="utf-8")
    assert HistoricalProvider(history.root).insights is None


def test_offline_month_from_bronze_to_dashboard(history, monkeypatch):
    """Run the same CLI as the README from a cached, deterministic fixture."""
    monkeypatch.setattr(run_historical_etl, "ROOT", history.root)
    monkeypatch.setenv("FLIGHTPULSE_HISTORICAL_MONTH", "202004")
    bronze = history.root / "data" / "bronze" / "zenodo"
    bronze.mkdir(parents=True)
    starts = pd.date_range("2020-04-01", periods=30, tz="UTC")
    records = pd.DataFrame({
        "firstseen": starts, "lastseen": starts + pd.offsets.Hour(), "day": starts,
        "aircraft_uid": "22bb33cc-1234-4321-9876-123456789abc", "callsign": "TEST",
        "origin": " k1a2 ", "destination": "LFPG",
        "latitude_1": 47, "longitude_1": 2, "altitude_1": 1000,
        "latitude_2": 49, "longitude_2": 3, "altitude_2": 1200,
    })
    pd.concat([records, records.head(3)]).to_csv(bronze / "flightlist_202004.csv.gz", index=False)
    run_historical_etl.main()

    assert client.get("/api/ready").is_success
    assert client.get("/api/pipeline/status").json()["gold_ready"]
    report = client.get("/api/analytics/overview").json()["gold"]
    assert report["metrics"]["flights"] == 30
    assert report["metrics"]["aircraft"] == 1
    assert report["metrics"]["median_minutes"] == 60
    assert report["routes"] == [{"origin": "K1A2", "destination": "LFPG", "flights": 30}]
    assert len(client.get("/api/airports/K1A2/departures").json()) == 30
    assert len(report["forecast"]["backtest"]) == 9
    assert report["forecast"]["ridge_mae"] == report["forecast"]["weekly_mae"] == 0
