# FlightPulse

FlightPulse processes historical aviation data into queryable Parquet files and serves an interactive map, aircraft histories, airport activity, and traffic summaries. The pipeline uses Python and Airflow, with FastAPI and React serving the application.

## From flight archive to dashboard

```mermaid
flowchart TD
    subgraph batch["Batch pipeline"]
        direction TB
        zenodo["Zenodo · OpenSky flight archive<br/>One month at a time"]
        runner["Airflow DAG or Python CLI<br/>Download the configured month"]
        bronze["BRONZE · Compressed CSV<br/>Source metadata and checksum"]
        silver["SILVER · Normalized Parquet<br/>UTC timestamps and deduplicated flight IDs"]
        gold["GOLD · Daily traffic Parquet<br/>Group by date, origin, and destination"]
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

    silver -->|"Historical reads"| api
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

The Python CLI produces Bronze, Silver, and Gold locally. Airflow adds quality checks, exports daily aggregates, and can load all three layers into BigQuery. The historical API reads Silver directly, so the dashboard has no warehouse dependency. Airflow tasks exchange file paths and small metadata through XCom.

## Run the demo

From the repository root, build and run the web image with Docker:

```powershell
docker build -t flightpulse:local .
docker run --rm -p 127.0.0.1:8000:8000 flightpulse:local
```

Open [the dashboard](http://127.0.0.1:8000/) or [the API docs](http://127.0.0.1:8000/docs). The image starts with a labeled synthetic dataset and needs no credentials.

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

The ETL downloads one month from Zenodo, April 2020 by default. It writes Bronze under `data/bronze/zenodo`, monthly Silver files under `data/silver`, and daily Gold aggregates under `data/gold`. Skip the ETL command if you already have the desired Silver export.

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open [the development dashboard](http://localhost:5173). The map shows first airborne reports from a sample of up to 5,000 archived flight records. Aircraft history uses the archive's anonymized IDs and exposes first and last reported positions.

| Workflow | Guide |
| --- | --- |
| Schedule historical ETL and export analytics | [Airflow setup](docs/airflow-setup.md) |
| Configure the optional warehouse load | [BigQuery setup](docs/gcp-setup.md) |
| Serve a read-only Silver export from Docker | [Deployment](docs/deployment.md) |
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

GitHub Actions runs the Python and frontend suites, builds the Docker image, and checks that its readiness endpoint, dashboard, and synthetic API work together.

## Data attribution

The [OpenSky 2020 archive](https://doi.org/10.5281/zenodo.5378074) by Xavier Olive, Martin Strohmeier, and Jannis Lübbe is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The dashboard plots its normalized first reports on a [Natural Earth](https://www.naturalearthdata.com/) basemap.
