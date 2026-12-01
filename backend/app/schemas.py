from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


AIRCRAFT_ID_PATTERN = r"^(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})$"
MAX_EPOCH = 253402300799


class StateQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    timestamp: int | None = Field(default=None, ge=0, le=MAX_EPOCH)
    icao24: list[str] = Field(default_factory=list, max_length=20)
    lamin: float | None = Field(default=None, ge=-90, le=90)
    lomin: float | None = Field(default=None, ge=-180, le=180)
    lamax: float | None = Field(default=None, ge=-90, le=90)
    lomax: float | None = Field(default=None, ge=-180, le=180)
    extended: bool = False
    callsign: str | None = Field(default=None, max_length=8)
    origin_country: str | None = Field(default=None, max_length=80)
    min_altitude: float | None = None
    max_altitude: float | None = None
    min_speed: float | None = Field(default=None, ge=0)
    max_speed: float | None = Field(default=None, ge=0)
    on_ground: bool | None = None
    category: int | None = Field(default=None, ge=0)
    position_source: int | None = Field(default=None, ge=0, le=3)

    @field_validator("icao24")
    @classmethod
    def validate_icao24(cls, values: list[str]) -> list[str]:
        normalized = []
        for value in values:
            item = value.strip().lower()
            if not re.fullmatch(AIRCRAFT_ID_PATTERN, item):
                raise ValueError("Use a six-character ICAO address or a historical aircraft UUID")
            normalized.append(item)
        return normalized

    @model_validator(mode="after")
    def validate_bounds(self) -> "StateQuery":
        values = (self.lamin, self.lomin, self.lamax, self.lomax)
        if any(value is not None for value in values) and any(value is None for value in values):
            raise ValueError("lamin, lomin, lamax and lomax must be provided together")
        if self.lamin is not None and self.lamax is not None and self.lamin >= self.lamax:
            raise ValueError("lamin must be less than lamax")
        if self.lomin is not None and self.lomax is not None and self.lomin >= self.lomax:
            raise ValueError("lomin must be less than lomax")
        if self.min_altitude is not None and self.max_altitude is not None and self.min_altitude > self.max_altitude:
            raise ValueError("min_altitude must not exceed max_altitude")
        if self.min_speed is not None and self.max_speed is not None and self.min_speed > self.max_speed:
            raise ValueError("min_speed must not exceed max_speed")
        return self


class AircraftState(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    icao24: str
    callsign: str | None = None
    origin_country: str | None = None
    time_position: int | None = None
    last_contact: int | None = None
    longitude: float | None = None
    latitude: float | None = None
    baro_altitude: float | None = None
    on_ground: bool | None = None
    velocity: float | None = None
    true_track: float | None = None
    vertical_rate: float | None = None
    sensors: list[int] | None = None
    geo_altitude: float | None = None
    squawk: str | None = None
    spi: bool | None = None
    position_source: int | None = None
    category: int | None = None
    observation_time: int | None = None
    ingestion_time: datetime | None = None
    source: str = "synthetic"


class StatesResponse(BaseModel):
    source: str
    observation_time: int | None = None
    states: list[AircraftState]
    returned_count: int
    quota: dict[str, str] = Field(default_factory=dict)


class FlightRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    icao24: str | None = None
    first_seen: int | None = None
    last_seen: int | None = None
    callsign: str | None = None
    est_departure_airport: str | None = None
    est_arrival_airport: str | None = None


class TrackResponse(BaseModel):
    source: str
    icao24: str
    path: list[dict[str, Any]]


class ErrorResponse(BaseModel):
    detail: str
