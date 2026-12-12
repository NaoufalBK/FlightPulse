# FlightPulse

FlightPulse turns the OpenSky monthly archive into an interactive airspace map and a set of operational KPIs. It answers three questions. How much traffic was observed each day? Where were aircraft movements concentrated? How accurately could we have anticipated the following day's volume?

[Historical setup](#reproduce-the-historical-pipeline) · [Gold tables](#gold-tables) · [Forecast evaluation](#forecast-evaluation) · [API](docs/api-reference.md)

## April 2020 in numbers

The pipeline processed **842,772 distinct flights** over 30 days. Daily traffic ranged from **19,729** to **34,803**. Using the monthly average alone to size a daily batch would underestimate the peak by about 6,711 records.

![Traffic dashboard showing daily activity, forecast errors, the ten busiest airports, route rankings and coverage](docs/traffic.png)

### KPI definitions and results

| Network KPI | April 2020 | Calculation |
| --- | ---: | --- |
| Flights | 842,772 | Distinct flight IDs after deduplication |
| Active aircraft | 74,257 | Distinct non-null anonymized aircraft IDs over the month |
| Mean daily flights | 28,092.4 | Flights divided by observed UTC days |
| Peak day | 34,803 on Apr 1 | Maximum daily flight count |
| Lowest day | 19,729 on Apr 12 | Minimum observed daily flight count |
| Daily active aircraft | 15,646 on Apr 1 | Distinct aircraft per UTC day. An aircraft can appear on multiple days. |
| Day-over-day change | −24.13% on Apr 12 | Percentage change from the preceding calendar day. Blank after a gap or on day one. |
| Valid durations | 842,772 | Finite, positive intervals between first and last airborne reports |
| Median / P90 duration | 52.3 / 193.7 min | 50th and 90th percentiles over those intervals |

The daily series uses the **last** reported UTC timestamp. A flight first seen on March 31 can count toward April 1. Durations measure the observed interval and exclude unobserved segments and time at the gate.

| Airport and route KPI | April 2020 | Calculation |
| --- | ---: | --- |
| Airport codes | 10,921 | Distinct four-character alphanumeric codes across both endpoints |
| Departures / arrivals | 650,699 / 714,755 | Known origins and destinations counted independently |
| Airport movements | 1,365,454 | Departures plus arrivals. Each flight contributes zero, one or two. |
| Busiest airport | KORD · 23,730 | 12,040 arrivals and 11,690 departures |
| Net arrivals | +350 at KORD | Recorded arrivals minus departures at that airport |
| Flights with a missing or invalid endpoint | 281,049 | At least one unusable airport code |
| Same-airport flights | 103,782 | Two usable, identical codes |
| Flights eligible for route analysis | 457,941 (54.34%) | Two usable, distinct codes, divided by all flights for coverage |
| Directional routes | 111,242 | Distinct ordered origin and destination pairs |
| Most observed route | RJTT → RJFF · 576 | Flight count in that direction |
| Top ten route share | 1.09% | Flights on the ten busiest pairs divided by eligible flights |

**How to use these figures.** KORD is a good starting point for investigating airport workload. Its positive balance can reflect uneven observation coverage. Missing endpoints and same-airport flights together exclude 384,831 records from route rankings. The archive estimates airports from observations and cannot establish passenger demand, revenue, delay rates or staffing needs.

### Forecast evaluation

Each morning in the simulation, a ridge regression predicts the next daily count from the previous day, the same weekday last week and the previous seven-day mean. The model uses a fixed L2 penalty of 1 and an unpenalized intercept. The pipeline refits the scaler and model on earlier observations at every cutoff. The first 21 days give 14 training examples after lag construction. No random split or future observations enter training.

| Method | Mean absolute error, Apr 22–30 | May 1 simulation |
| --- | ---: | ---: |
| Same weekday last week | **1,575 flights/day** | 29,005 flights |
| Ridge regression | 2,052 flights/day | 28,645 flights |

Use the **prior-week baseline** as the reference for this archive. Its average absolute error was 477 flights lower across nine one-day forecasts. May 1 falls outside this extract, so neither estimate has a verified outcome here. More months and multiple seasonal windows are needed before operational use. The pipeline suppresses forecasts for fewer than 28 days or any gap in the daily series.

### Explore the records

![Airspace explorer with 5,000 first airborne reports from the April archive](docs/airspace.png)

- **Airspace** displays up to 5,000 geolocated first reports. Filter by callsign, zoom, then select a point or observation row to open aircraft history and inspect track endpoints.
- **Traffic** uses the entire archive. Pick a bar to see daily counts and changes. Expand the two tables for exact counts and backtest predictions. Select an airport code and run the arrival or departure search. Detail queries return up to 2,000 records.
- **Pipeline** reports whether the matching Gold snapshot is available. **API inspector** lets you run the underlying queries, including the overview.

## Gold tables

The historical CLI and Airflow use the same [transform](pipeline/src/gold.py). Monthly files live under `data/gold/YYYYMM/`.

| File | Grain | April output |
| --- | --- | ---: |
| `network_daily.parquet` | UTC day with flights, active aircraft and percentage change | 30 rows |
| `airports.parquet` | Airport with arrivals, departures, movements and net arrivals | 10,921 rows |
| `routes.parquet` | Ordered airport pair with flight count | 111,242 rows |
| `insights.json` | Network KPIs, daily series, top ten lists, forecast and backtest | 1 snapshot |

The shared `data/gold/traffic_daily.parquet` retains the source day and endpoint groups, including missing codes, for the existing Airflow export and optional BigQuery load. Its 384,427 groups contain flight counts, distinct aircraft and mean duration in seconds. Use the monthly tables for the dashboard's eligibility rules.

Gold checks flight IDs and dates, reconciles daily counts, airport movements and eligible route totals, then writes the serving snapshot last. The API checks the month, Silver SHA-256 and flight totals before using it. Missing or mismatched snapshots fall back to basic Silver analytics. Restart the API after replacing exports.

## From flight archive to dashboard

```mermaid
flowchart TD
    subgraph batch["Batch pipeline"]
        direction TB
        zenodo["Zenodo · OpenSky flight archive<br/>One month at a time"]
        runner["Airflow DAG or Python CLI<br/>Download the configured month"]
        bronze["BRONZE · Compressed CSV<br/>Source metadata and checksum"]
        silver["SILVER · Normalized Parquet<br/>UTC timestamps and deduplicated flight IDs"]
        gold["GOLD · Network, airports and routes<br/>Daily aggregates and forecast backtest"]
        quality["Airflow quality checks<br/>Coverage, coordinates, unique IDs, and counts"]
        export["Local analytics export<br/>traffic_daily.parquet"]
        warehouse[("BigQuery<br/>Optional Bronze, Silver, and Gold tables")]

        zenodo --> runner --> bronze --> silver --> gold
        gold -->|"Airflow"| quality --> export
        export -.->|"Optional batch load of all three layers"| warehouse
    end

    subgraph app["Web application · one Docker image"]
        direction TB
        api["FastAPI · Provider and snapshot cache<br/>States, flight history, airports, and analytics"]
        ui["React and Leaflet<br/>Airspace map, observation log, and API inspector"]
        api -->|"Same-origin JSON API"| ui
    end

    demo["Synthetic provider<br/>Credential-free demo"]
    live["OpenSky REST API<br/>Authorized live mode"]

    silver -->|"Flight records"| api
    gold -->|"Verified insights.json"| api
    demo -.->|"Demo mode"| api
    live -.->|"Live mode"| api

    classDef source fill:#e5efeb,stroke:#3a7166,color:#173630
    classDef bronzeLayer fill:#f4e3d8,stroke:#a55738,color:#572e20
    classDef silverLayer fill:#e8eef2,stroke:#567083,color:#293f4d
    classDef goldLayer fill:#f4edce,stroke:#927333,color:#4d3e1a
    classDef application fill:#193b40,stroke:#39737a,color:#fff8e9
    classDef optional fill:#eee9f3,stroke:#786789,color:#42374b
    class zenodo source
    class bronze bronzeLayer
    class silver silverLayer
    class gold goldLayer
    class api,ui application
    class demo,live,warehouse optional
```

The Python CLI produces Bronze, Silver, and Gold locally. Airflow adds quality checks, exports daily aggregates, and can load all three layers into BigQuery. The historical API reads Silver records and Gold insights locally. No warehouse is required. Airflow tasks exchange file paths and small metadata through XCom.

## Run the demo

From the repository root, build and run the web image with Docker:

```powershell
docker build -t flightpulse:local .
docker run --rm -p 127.0.0.1:8000:8000 flightpulse:local
```

Open [the dashboard](http://127.0.0.1:8000/) or [the API docs](http://127.0.0.1:8000/docs). The image starts with three synthetic observations and needs no credentials. Follow the historical setup below for the Gold dashboard and forecast.

## Reproduce the historical pipeline

Use Python 3.12 and Node.js 22.12 or later. From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m scripts.run_historical_etl
$env:FLIGHTPULSE_DATA_MODE = "historical"
python -m uvicorn backend.app.main:app --reload --port 8000
```

The ETL downloads one month from Zenodo, April 2020 by default. It writes Bronze under `data/bronze/zenodo`, monthly Silver files under `data/silver`, and the tables above under `data/gold`. The command reuses a cached Bronze file. Set `FLIGHTPULSE_HISTORICAL_MONTH` to choose another supported YYYYMM before running it. The API selects the latest named Silver file on startup.

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

For April 2020, run `python -m scripts.verify_april_report` from the repository root to verify the source checksum, exported totals, README KPI values and both forecast rows offline.

Open [the development dashboard](http://localhost:5173). The map shows first airborne reports from a sample of up to 5,000 archived flight records. Aircraft history uses the archive's anonymized IDs and exposes first and last reported positions.

| Workflow | Guide |
| --- | --- |
| Schedule historical ETL and export analytics | [Airflow setup](docs/airflow-setup.md) |
| Configure the optional warehouse load | [BigQuery setup](docs/gcp-setup.md) |
| Serve Silver and Gold from Docker | [Deployment](docs/deployment.md) |
| Inspect endpoints and field definitions | [API reference](docs/api-reference.md) · [Data dictionary](docs/data-dictionary.md) |

## Live and synthetic data

Live mode uses server-side OpenSky OAuth credentials and requires provider authorization. Use `.env.example` as a starting point for local configuration. Historical OpenSky REST extraction remains disabled pending authorization. The standalone synthetic ETL exercise, `python -m scripts.run_synthetic_etl`, runs extraction and validation locally without an external provider.

## Checks

```powershell
python -m pytest backend/tests pipeline/tests
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

The [offline historical integration test](backend/tests/test_api.py) runs the CLI against a generated 30-day archive with duplicate records. It verifies the API totals, normalized airport search, duration and forecast without a download.

GitHub Actions runs the Python and frontend suites, builds the Docker image, and checks that its readiness endpoint, dashboard, and synthetic API work together.

## Data attribution

The [OpenSky 2020 archive](https://doi.org/10.5281/zenodo.5378074) by Xavier Olive, Martin Strohmeier, and Jannis Lübbe is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The dashboard plots its normalized first reports on a [Natural Earth](https://www.naturalearthdata.com/) basemap.
