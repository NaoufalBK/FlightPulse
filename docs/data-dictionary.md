# Aircraft observation data dictionary

| Field | Meaning | Unit |
|---|---|---|
| `icao24` | Aircraft transponder identifier | six-character hexadecimal |
| `callsign` | Reported callsign | trimmed text |
| `origin_country` | Country inferred by OpenSky from the aircraft identifier | text; not departure country |
| `latitude`, `longitude` | Reported position | decimal degrees |
| `baro_altitude`, `geo_altitude` | Barometric/geometric altitude | metres |
| `velocity` | Ground speed | metres per second |
| `true_track` | Track over ground | degrees clockwise from north |
| `vertical_rate` | Climb/descent rate | metres per second |
| `on_ground` | Whether the aircraft is reported on the ground | boolean |
| `source_observation_time_utc` | Provider snapshot timestamp | UTC timestamp |
| `ingestion_time` | Time FlightPulse received the record | UTC timestamp |
| `observation_id` | Deterministic identity for deduplication | SHA-256 string |
| `movement_status` | Derived ground/climbing/descending/level label | categorical |

## Historical flight-list fields

The Zenodo connector preserves the CC-BY flight-list source columns, including `callsign`, `number`, anonymized `aircraft_uid`, `typecode`, `origin`, `destination`, `firstseen`, `lastseen`, `day`, and first/last detected position and altitude fields. Silver adds UTC timestamps, duration and a deterministic `flight_id`. Gold includes the source-day aggregate and [monthly network, airport and route tables](../README.md#gold-tables).

The API uses the existing `icao24` field for the archive's anonymized aircraft UUID. Each mapped observation is the first airborne report for a flight; the observation timestamp is its original UTC time. Archive tracks expose the first and last reported positions. Ground speed and geometric altitude are unavailable in this archive.
