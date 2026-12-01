from __future__ import annotations

from pathlib import Path


def run_query(sql_path: Path, parameters: dict[str, object] | None = None):
    """Run a parameterized SQL file only after BigQuery is configured."""
    from google.cloud import bigquery

    client = bigquery.Client()
    sql = sql_path.read_text(encoding="utf-8")
    query_parameters = []
    for name, value in (parameters or {}).items():
        query_parameters.append(bigquery.ScalarQueryParameter(name, "STRING", value))
    job_config = bigquery.QueryJobConfig(query_parameters=query_parameters)
    return client.query(sql, job_config=job_config).result()
