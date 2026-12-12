# Deploy FlightPulse

The root Dockerfile builds the React dashboard and packages it with FastAPI. The browser uses the same origin for both, and container port 8000 serves the dashboard, API, and OpenAPI docs. The image runs as a non-root user and defaults to synthetic demo data.

The image installs frontend dependencies from `frontend/package-lock.json` and Python dependencies constrained by `backend/requirements.lock`. Update the lockfiles together with dependency changes and rerun the smoke checks.

## Verify the demo image

From the repository root:

```powershell
docker build -t flightpulse:local .
docker run --rm -p 127.0.0.1:8000:8000 flightpulse:local
```

Open [the dashboard](http://127.0.0.1:8000/). The [readiness route](http://127.0.0.1:8000/api/ready) should return HTTP 200. The [state endpoint](http://127.0.0.1:8000/api/aircraft/states) should return three synthetic observations.

## Serve the historical archive

Use the matching local Silver and Gold exports if both are available. Otherwise use the historical ETL command in the [README](../README.md) to prepare the configured month. Stop the demo instance before reusing its port.

```powershell
docker run --rm -p 127.0.0.1:8000:8000 -e FLIGHTPULSE_DATA_MODE=historical `
  --mount "type=bind,source=$($PWD.Path)\data\silver,target=/app/data/silver,readonly" `
  --mount "type=bind,source=$($PWD.Path)\data\gold,target=/app/data/gold,readonly" flightpulse:local
```

The API reads the latest named `silver_YYYYMM.parquet` export. Restart the process when replacing an export. Readiness returns HTTP 503 if the export is absent or unreadable. The image excludes local archives, credentials, and raw data from its build context.

## Host the portfolio demo

The Vercel package targets the public April 2020 archive. Package the verified public source into an isolated folder before deploying. The packaging command validates the source checksum, rebuilds Silver, compresses the fields used by the API, binds the Gold report to that compressed file, and copies the runtime code into that folder.

```powershell
python -m scripts.run_historical_etl
python -m scripts.package_vercel_archive data/bronze/zenodo/flightlist_202004.csv.gz output/flightpulse-vercel
vercel deploy output/flightpulse-vercel --project flightpulse --prod
```

Verify `/` and `/api/ready`. Confirm `gold_ready` is true in `/api/pipeline/status` and `gold.metrics.flights` is 842772 in `/api/analytics/overview`. Vercel serves the read-only export alongside the dashboard. Run batch ETL or Airflow separately when preparing another archive.

Use a container host that can route HTTPS traffic to container port 8000 and probe `/api/ready`. Choose demo mode for a credential-free deployment. Historical mode additionally needs the Silver export supplied as a read-only runtime file under `/app/data/silver`. Supply `/app/data/gold/YYYYMM/insights.json` for full analytics. The built-in basemap uses public-domain Natural Earth coastline data and has no tile-service dependency.

A static frontend host is also supported. Set `VITE_API_BASE_URL` to the HTTPS backend origin at build time and add the exact frontend origin to `FLIGHTPULSE_CORS_ORIGINS` on the backend. Vite development requests are proxied locally to port 8000.

Keep OpenSky live access private until you have provider authorization, credentials, and quota controls at the service boundary. The in-process cache reduces repeat requests within one instance. Airflow and BigQuery are optional batch infrastructure outside the web image.
