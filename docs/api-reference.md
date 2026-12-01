# API reference

Start the backend with `uvicorn backend.app.main:app --reload --port 8000` and open `/docs`.

| Route | Purpose |
|---|---|
| `GET /api/health` | Service and data-mode status |
| `GET /api/ready` | Readiness, including a readable Silver export in historical mode |
| `GET /api/capabilities` | Supported operations |
| `GET /api/aircraft/states` | Validated state snapshot query; callsign, country, altitude, speed and status filters are applied locally |
| `GET /api/aircraft/{icao24}` | One aircraft from the selected snapshot |
| `GET /api/aircraft/{icao24}/flights` | Historical flight records |
| `GET /api/aircraft/{icao24}/track` | Aircraft trajectory |
| `GET /api/flights` | Historical flight records |
| `GET /api/airports/{icao}/arrivals` | Airport arrival records |
| `GET /api/airports/{icao}/departures` | Airport departure records |
| `GET /api/analytics/overview` | Snapshot analytics |
| `GET /api/analytics/traffic` | Airborne versus ground counts |
| `GET /api/analytics/countries` | Origin-country distribution |
| `GET /api/analytics/altitudes` | Coarse altitude bands |
| `GET /api/analytics/speeds` | Mean and maximum observed speed |
| `GET /api/pipeline/status` | Local/cloud pipeline status |

Historical Zenodo mode is the default and clearly labels the real historical source. Synthetic data is available only when `FLIGHTPULSE_DATA_MODE=demo` is set explicitly.

The archive uses an anonymized UUID in the `icao24` field. Historical states return up to 5,000 first airborne reports, and overview metrics summarize that unfiltered sample. Historical flights return up to 2,000 records. Without an explicit interval, they search the active export. An explicit `begin` and `end` uses Unix seconds and a half-open interval, applied to the last report for arrivals and the first report for other flight queries. The archive's track endpoint returns first and last reported positions.
