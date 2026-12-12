import os
import subprocess
import sys


def test_vercel_entrypoint_selects_historical_mode() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from fastapi.testclient import TestClient
from app import app

with TestClient(app) as client:
    assert client.get("/api/capabilities").json()["data_mode"] == "historical"
""",
        ],
        env={**os.environ, "FLIGHTPULSE_DATA_MODE": "demo"},
        check=True,
    )
