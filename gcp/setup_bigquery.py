"""Create FlightPulse BigQuery tables after credentials and billing are configured."""

from __future__ import annotations

import os

from gcp.schemas import (
    BRONZE_FLIGHT_SCHEMA,
    GOLD_TRAFFIC_SCHEMA,
    OBSERVATION_SCHEMA,
    PIPELINE_RUN_SCHEMA,
    SILVER_FLIGHT_SCHEMA,
)


def create_tables() -> None:
    from google.cloud import bigquery

    project_id = os.environ["FLIGHTPULSE_GCP_PROJECT"]
    dataset_id = os.getenv("FLIGHTPULSE_BQ_DATASET", "flightpulse")
    client = bigquery.Client(project=project_id)
    dataset_ref = bigquery.Dataset(f"{project_id}.{dataset_id}")
    dataset_ref.location = os.getenv("FLIGHTPULSE_BQ_LOCATION", "EU")
    client.create_dataset(dataset_ref, exists_ok=True)
    tables = (
        ("aircraft_observations", OBSERVATION_SCHEMA),
        ("pipeline_runs", PIPELINE_RUN_SCHEMA),
        ("bronze_flights", BRONZE_FLIGHT_SCHEMA),
        ("silver_flights", SILVER_FLIGHT_SCHEMA),
        ("gold_traffic_daily", GOLD_TRAFFIC_SCHEMA),
    )
    for table_name, schema in tables:
        table = bigquery.Table(f"{project_id}.{dataset_id}.{table_name}")
        table.schema = [bigquery.SchemaField(item["name"], item["type"], mode=item["mode"]) for item in schema]
        client.create_table(table, exists_ok=True)


if __name__ == "__main__":
    create_tables()
