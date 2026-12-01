from pathlib import Path

import pandas as pd
import pytest
import requests

from pipeline.src.historical import OpenSkyHistoricalRestConnector, ZenodoHistoricalConnector, bronze_to_silver, silver_to_gold


def test_zenodo_connector_defaults_to_bounded_cc_by_month(tmp_path: Path) -> None:
    connector = ZenodoHistoricalConnector(tmp_path)
    assert connector.month == "202004"
    assert "flightlist_20200401_20200430.csv.gz" in connector.url


def test_rest_connector_is_disabled_by_default() -> None:
    with pytest.raises(PermissionError):
        OpenSkyHistoricalRestConnector(enabled=False).fetch()


def test_interrupted_download_leaves_no_bronze_artifact(tmp_path, monkeypatch) -> None:
    class InterruptedResponse(requests.Response):
        def iter_content(self, chunk_size: int):
            yield b"partial archive"
            raise requests.ConnectionError("interrupted")

    response = InterruptedResponse()
    response.status_code = 200
    response._content = b""
    response._content_consumed = True
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)

    with pytest.raises(requests.ConnectionError):
        ZenodoHistoricalConnector(tmp_path).download()

    assert not list((tmp_path / "bronze" / "zenodo").glob("*.csv.gz"))


def test_bronze_to_silver_to_gold(tmp_path: Path) -> None:
    bronze = tmp_path / "flightlist_202004.csv.gz"
    pd.DataFrame([{
        "callsign": "FP001 ", "number": "1", "aircraft_uid": "a1", "typecode": "A320",
        "origin": "LFPG", "destination": "EDDF", "firstseen": 1587000000,
        "lastseen": 1587003600, "day": "2020-04-15", "latitude_1": 48.8,
        "longitude_1": 2.3, "altitude_1": 1000, "latitude_2": 50.1,
        "longitude_2": 8.6, "altitude_2": 9000,
    }]).to_csv(bronze, index=False, compression="gzip")
    silver = bronze_to_silver(bronze, tmp_path / "silver")
    gold = silver_to_gold(silver, tmp_path / "gold")
    assert len(silver) == 1
    assert silver.iloc[0]["firstseen_utc"] == pd.Timestamp("2020-04-16T01:20:00Z")
    assert silver.iloc[0]["duration_seconds"] == 3600
    assert gold.iloc[0]["flights"] == 1
