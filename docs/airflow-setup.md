# Airflow setup

Docker Desktop with WSL2 is the recommended Windows path. From the repository root:

```powershell
docker compose -f airflow/docker-compose.yml up airflow
```

The supplied DAG uses the Zenodo historical connector and writes Bronze, Silver, Gold, and dashboard exports under `data/`. Airflow listens on loopback. BigQuery loading is disabled in this Compose configuration. To enable it in an authorized environment, use a Compose override with the project settings, add a read-only mount for the `gcp/` module, and supply credentials through your approved mechanism.

The DAG passes file paths and small metadata between tasks. It does not put raw JSON or DataFrames in XCom.
