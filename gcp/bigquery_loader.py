from __future__ import annotations

from pathlib import Path


def load_dataframe(
    frame,
    project_id: str,
    dataset_id: str,
    table_id: str,
    job_id: str,
    location: str | None = None,
) -> str:
    """Batch-load a DataFrame when google-cloud-bigquery is configured.

    Import is lazy so demo mode remains usable without GCP dependencies.
    """
    from google.cloud import bigquery

    from google.api_core.exceptions import Conflict

    client = bigquery.Client(project=project_id, location=location)
    table_ref = f"{project_id}.{dataset_id}.{table_id}"
    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_APPEND")
    try:
        job = client.load_table_from_dataframe(frame, table_ref, job_id=job_id, job_config=job_config)
    except Conflict:
        job = client.get_job(job_id, location=location)
    job.result()
    return table_ref


def load_json_file(path: Path, *args, **kwargs) -> str:
    import pandas as pd

    frame = pd.read_json(path)
    return load_dataframe(frame, *args, **kwargs)


def load_historical_layers(
    root: Path,
    project_id: str,
    dataset_id: str,
    job_prefix: str = "flightpulse",
    location: str = "EU",
) -> dict[str, str]:
    """Batch-load the latest local Bronze/Silver/Gold exports into BigQuery."""
    import pandas as pd
    from google.api_core.exceptions import NotFound
    from google.cloud import bigquery

    bronze = sorted((root / "data" / "bronze" / "zenodo").glob("*.csv.gz"))
    silver = sorted((root / "data" / "silver").glob("silver_*.parquet"))
    gold = sorted((root / "data" / "gold").glob("traffic_daily.parquet"))
    if not bronze or not silver or not gold:
        raise FileNotFoundError("Run the historical ETL before loading BigQuery")

    client = bigquery.Client(project=project_id, location=location)
    layers = {
        "bronze": ("bronze_flights", bronze[-1], lambda path: pd.read_csv(path, compression="gzip")),
        "silver": ("silver_flights", silver[-1], pd.read_parquet),
        "gold": ("gold_traffic_daily", gold[-1], pd.read_parquet),
    }
    loaded = {}
    for name, (table_id, path, read_frame) in layers.items():
        job_id = f"{job_prefix}_{name}"
        table_ref = f"{project_id}.{dataset_id}.{table_id}"
        try:
            existing_job = client.get_job(job_id, location=location)
        except NotFound:
            existing_job = None
        if existing_job is not None:
            existing_job.result()
            loaded[name] = table_ref
            continue
        loaded[name] = load_dataframe(read_frame(path), project_id, dataset_id, table_id, job_id, location)
    return loaded
