"""Collect one authenticated OpenSky state-vector response as raw JSON."""

from __future__ import annotations

from pathlib import Path

from flightpulse.opensky import OpenSkyClient, TokenManager
from pipeline.src.extract import extract_states


RAW_DATA_DIR = Path("data/raw")


def main() -> None:
    client = OpenSkyClient(TokenManager.from_environment())
    metadata = extract_states(client.states_all, RAW_DATA_DIR, "opensky")
    print(f"Saved {metadata.record_count} states to {metadata.path}")


if __name__ == "__main__":
    main()
