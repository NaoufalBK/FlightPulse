"""Run extraction, transformation and local validation without external services."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pipeline.src.extract import save_raw_response
from pipeline.src.transform import transform_states
from pipeline.src.validate import validate_clean_data, validate_raw_response


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"


def synthetic_payload() -> dict[str, object]:
    return {
        "time": 1700000000,
        "states": [
            ["3c6444", "FPDEMO1 ", "Germany", 1700000000, 1700000001, 2.35, 48.85, 9000, False, 100, 90, 1.0, None, 9100, None, False, 0, 3],
            ["3e1bf9", "FPDEMO2 ", "France", 1700000000, 1700000001, 8.68, 50.11, 0, True, 0, 180, 0, None, 0, None, False, 0, 3],
        ],
    }


def main() -> None:
    payload = synthetic_payload()
    raw_errors = validate_raw_response(payload)
    if raw_errors:
        raise RuntimeError(raw_errors)
    run_id = datetime.now(timezone.utc).strftime("synthetic-%Y%m%dT%H%M%SZ")
    metadata = save_raw_response(payload, RAW_DIR, run_id, "synthetic")
    result = transform_states(payload, run_id, "synthetic")
    clean_errors = validate_clean_data(result.clean)
    if clean_errors:
        raise RuntimeError(clean_errors)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output = PROCESSED_DIR / f"aircraft_observations_{run_id}.json"
    output.write_text(result.clean.to_json(orient="records", date_format="iso", indent=2), encoding="utf-8")
    print(json.dumps({
        "run_id": run_id,
        "raw_path": str(metadata.path),
        "processed_path": str(output),
        "extracted": metadata.record_count,
        "transformed": len(result.clean),
        "rejected": len(result.rejected),
    }, indent=2))


if __name__ == "__main__":
    main()
