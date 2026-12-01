"""Authenticated OpenSky client used by the extraction scripts."""

from __future__ import annotations

import os
import logging
import time
from typing import Any

import requests
from dotenv import load_dotenv


load_dotenv()

API_BASE_URL = "https://opensky-network.org/api"
TOKEN_URL = (
    "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/"
    "openid-connect/token"
)
logger = logging.getLogger(__name__)


class OpenSkyRateLimitError(requests.HTTPError):
    """Raised when OpenSky asks the caller to wait before retrying."""

    def __init__(self, response: requests.Response) -> None:
        retry_after = response.headers.get("X-Rate-Limit-Retry-After-Seconds")
        message = "OpenSky rate limit reached"
        if retry_after:
            message += f"; retry after {retry_after} seconds"
        super().__init__(message, response=response)
        self.retry_after = retry_after


class TokenManager:
    """Fetch and refresh an OAuth2 client-credentials token."""

    def __init__(self, client_id: str, client_secret: str, timeout: float = 10) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout
        self._token: str | None = None
        self._expires_at = 0.0

    @classmethod
    def from_environment(cls) -> "TokenManager":
        client_id = os.getenv("OPENSKY_CLIENT_ID")
        client_secret = os.getenv("OPENSKY_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise RuntimeError(
                "Set OPENSKY_CLIENT_ID and OPENSKY_CLIENT_SECRET in .env."
            )
        return cls(client_id, client_secret)

    def get_token(self) -> str:
        if self._token and time.monotonic() < self._expires_at:
            return self._token

        response = requests.post(TOKEN_URL, data={
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        }, timeout=self.timeout)
        response.raise_for_status()
        payload = response.json()
        self._token = payload["access_token"]
        self._expires_at = time.monotonic() + max(
            payload.get("expires_in", 1800) - 60,
            0,
        )
        return self._token

    def invalidate(self) -> None:
        self._token = None
        self._expires_at = 0.0


class OpenSkyClient:
    """Small client for the OpenSky endpoints used by FlightPulse."""

    def __init__(self, token_manager: TokenManager, timeout: float = 10, max_retries: int = 3) -> None:
        self.token_manager = token_manager
        self.session = requests.Session()
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.last_quota: dict[str, str] = {}

    def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        retry_on_401: bool = True,
    ) -> Any:
        for attempt in range(self.max_retries):
            try:
                response = self.session.get(
                    f"{API_BASE_URL}{path}",
                    params=params,
                    headers={"Authorization": f"Bearer {self.token_manager.get_token()}"},
                    timeout=self.timeout,
                )
            except requests.RequestException:
                if attempt == self.max_retries - 1:
                    raise
                time.sleep(2**attempt)
                continue

            self.last_quota = {
                key: value
                for key, value in response.headers.items()
                if key.lower().startswith("x-rate-limit")
            }
            if response.status_code == 401 and retry_on_401:
                self.token_manager.invalidate()
                return self._get(path, params, retry_on_401=False)
            if response.status_code == 429:
                raise OpenSkyRateLimitError(response)
            if response.status_code >= 500 and attempt < self.max_retries - 1:
                logger.warning("OpenSky upstream error status=%s attempt=%s", response.status_code, attempt + 1)
                time.sleep(2**attempt)
                continue
            response.raise_for_status()
            try:
                return response.json()
            except ValueError as error:
                raise requests.exceptions.JSONDecodeError(
                    "OpenSky returned invalid JSON", response.text, 0
                ) from error
        raise RuntimeError("OpenSky request failed after bounded retries")

    def states_all(
        self,
        *,
        timestamp: int | None = None,
        icao24: str | list[str] | None = None,
        lamin: float | None = None,
        lomin: float | None = None,
        lamax: float | None = None,
        lomax: float | None = None,
        extended: bool = False,
    ) -> Any:
        params = _state_params(
            timestamp, icao24, lamin, lomin, lamax, lomax, extended
        )
        return self._get("/states/all", params)

    def states_own(
        self,
        *,
        timestamp: int | None = None,
        icao24: str | list[str] | None = None,
        serials: int | list[int] | None = None,
    ) -> Any:
        params = _state_params(timestamp, icao24)
        if serials is not None:
            params["serials"] = serials
        return self._get("/states/own", params)

    def flights_all(self, begin: int, end: int) -> Any:
        return self._get("/flights/all", {"begin": begin, "end": end})

    def flights_arrival(self, airport: str, begin: int, end: int) -> Any:
        return self._get(
            "/flights/arrival",
            {"airport": airport, "begin": begin, "end": end},
        )

    def flights_departure(self, airport: str, begin: int, end: int) -> Any:
        return self._get(
            "/flights/departure",
            {"airport": airport, "begin": begin, "end": end},
        )

    def flights_aircraft(self, icao24: str, begin: int, end: int) -> Any:
        return self._get(
            "/flights/aircraft",
            {"icao24": icao24, "begin": begin, "end": end},
        )

    def track(self, icao24: str, timestamp: int | None = None) -> Any:
        params: dict[str, Any] = {"icao24": icao24}
        if timestamp is not None:
            params["time"] = timestamp
        return self._get("/tracks/all", params)


def _state_params(
    timestamp: int | None,
    icao24: str | list[str] | None,
    lamin: float | None = None,
    lomin: float | None = None,
    lamax: float | None = None,
    lomax: float | None = None,
    extended: bool = False,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if timestamp is not None:
        params["time"] = timestamp
    if icao24 is not None:
        params["icao24"] = icao24
    for name, value in {
        "lamin": lamin,
        "lomin": lomin,
        "lamax": lamax,
        "lomax": lomax,
    }.items():
        if value is not None:
            params[name] = value
    if extended:
        params["extended"] = 1
    return params
