import pandas as pd
import pytest

from pipeline.src.gold import build_insights, forecast


@pytest.fixture
def flights():
    return pd.DataFrame({
        "flight_id": list("abcde"),
        "aircraft_uid": list("XXYYZ"),
        "lastseen_utc": pd.to_datetime(["2020-04-01"] * 2 + ["2020-04-02"] * 2 + ["2020-04-04"], utc=True),
        "origin": [" lfpg ", "K1A2", "LFPG", None, "bad!"],
        "destination": ["K1A2", "LFPG", "LFPG", "lfpg", None],
        "duration_seconds": [60, 180, 0, None, -10],
    })


def test_gold_grains_and_coverage(flights):
    report, daily, airports, routes = build_insights(flights)
    m = report["metrics"]
    assert daily.flights.tolist() == [2, 2, 1]
    assert daily.aircraft.tolist() == [1, 1, 1]
    assert [row["change_pct"] for row in report["daily"]] == [None, 0, None]
    assert m["aircraft"] == 3 and m["movements"] == 7
    assert m["valid_durations"] == 2 and m["median_minutes"] == 2
    assert m["p90_minutes"] == pytest.approx(2.8)
    assert m["route_coverage_pct"] == 40 and m["top10_route_pct"] == 100
    assert m["same_airport"] == 1 and m["missing_endpoint"] == 2
    assert airports.iloc[0].to_dict() == {
        "airport": "LFPG", "arrivals": 3, "departures": 2, "net_arrivals": 1, "movements": 5,
    }
    assert len(routes) == routes.flights.sum() == 2


def test_unknown_endpoints_and_durations(flights):
    report, *_ = build_insights(flights.tail(1))
    assert report["airports"] == report["routes"] == []
    assert report["metrics"]["top10_route_pct"] is None
    assert report["metrics"]["median_minutes"] is None
    assert report["forecast"] is None


def test_invalid_silver_is_rejected(flights):
    with pytest.raises(ValueError, match="flight ID"):
        build_insights(pd.concat([flights, flights]))
    flights.loc[0, "lastseen_utc"] = pd.NaT
    with pytest.raises(ValueError, match="UTC"):
        build_insights(flights)


def test_forecast_does_not_train_on_target_or_future():
    days = pd.DataFrame({"date": pd.date_range("2020-04-01", periods=30), "flights": range(100, 130)})
    result = forecast(days)
    assert len(result["backtest"]) == 9
    assert result["date"] == "2020-05-01" and result["weekly_mae"] == 7
    days.loc[25:, "flights"] = 10000
    changed = forecast(days)
    for before, after in zip(result["backtest"][:5], changed["backtest"][:5]):
        assert before["ridge"] == after["ridge"] and before["weekly"] == after["weekly"]
    assert result["ridge"] != changed["ridge"]
    assert forecast(days.drop(8)) is None
    assert forecast(days[:27]) is None
    assert forecast(days.assign(flights=10))["ridge_mae"] == 0
