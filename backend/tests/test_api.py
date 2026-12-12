import os
from dataclasses import replace

import pandas as pd
import pytest

os.environ["FLIGHTPULSE_DATA_MODE"] = "demo"

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app import main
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
