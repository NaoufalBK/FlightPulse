# BigQuery setup

The repository contains explicit Bronze, Silver, and Gold schemas and a lazy-import batch loader in `gcp/`.

Set `FLIGHTPULSE_GCP_PROJECT` to an authorized project. The example uses dataset `flightpulse` in `EU`. Verify the project's billing and Sandbox settings before enabling a load.

Install the optional integration dependencies only when you are ready to configure GCP:

```powershell
pip install -r gcp/requirements.txt
```

Authenticate with Application Default Credentials:

```powershell
gcloud auth application-default login
```

When configuring the pipeline:

1. Confirm BigQuery Sandbox limits and table-expiration behavior.
2. Use Application Default Credentials or another approved secret mechanism.
3. Use the existing `flightpulse` dataset and create the Bronze, Silver, and Gold tables represented by `gcp/schemas.py`.
4. Keep `FLIGHTPULSE_BQ_ENABLED=true` only while ADC authentication is available.
5. Use `gcp.bigquery_loader.load_historical_layers` for deterministic batch loads with no public runtime queries.
6. Export optimized Gold results for the deployed API/dashboard; do not expose BigQuery directly to browsers.
7. Keep SQL bounded by partition/date filters.

Do not put service-account keys in the repository or frontend.
