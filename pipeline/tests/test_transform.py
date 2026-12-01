from pipeline.src.transform import transform_states
from pipeline.src.validate import validate_raw_response
from pipeline.src.metrics import summarize_pipeline


def test_transform_maps_state_vector_and_units() -> None:
    payload = {
        "time": 1700000000,
        "states": [[
            "3C6444", " FPDEMO1 ", "Germany", 1700000000, 1700000001,
            2.35, 48.85, 9000, False, 100, 90, 1, None, 9100, None, False, 0, 3,
        ]],
    }
    result = transform_states(payload, "run-1", "synthetic")
    row = result.clean.iloc[0]
    assert row["icao24"] == "3c6444"
    assert row["callsign"] == "FPDEMO1"
    assert round(row["speed_kmh"], 1) == 360.0
    assert result.rejected.empty


def test_transform_rejects_invalid_coordinates() -> None:
    payload = {"time": 1700000000, "states": [["3c6444", None, None, None, None, 181, 48]]}
    result = transform_states(payload, "run-1", "synthetic")
    assert result.clean.empty
    assert len(result.rejected) == 1


def test_validate_empty_response() -> None:
    assert validate_raw_response({"time": 1700000000, "states": None}) == []


def test_pipeline_metrics_are_truthful() -> None:
    payload = {"time": 1700000000, "states": []}
    result = transform_states(payload, "run-1", "synthetic")
    assert summarize_pipeline(result.clean, len(result.rejected))["transformed_count"] == 0
