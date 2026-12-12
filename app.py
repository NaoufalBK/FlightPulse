"""Vercel entrypoint for the public FlightPulse archive."""

import os

os.environ["FLIGHTPULSE_DATA_MODE"] = "historical"

from backend.app.main import app as app
