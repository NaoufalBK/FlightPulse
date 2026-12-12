"""Historical Bronze -> Silver -> Gold FlightPulse DAG."""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow.decorators import dag, task

from pipeline.src.historical import (
    OpenSkyHistoricalRestConnector,
    ZenodoHistoricalConnector,
    bronze_to_silver,
    silver_to_gold,
)

ROOT = Path(os.getenv("FLIGHTPULSE_ROOT", "/opt/flightpulse"))


@dag(
    dag_id="flight_ingestion_pipeline",
    start_date=datetime(2024, 1, 1),
    schedule=os.getenv("FLIGHTPULSE_DAG_SCHEDULE", "@daily"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["flightpulse", "historical", "bronze-silver-gold"],
)
def flight_ingestion_pipeline():
    @task
    def extract_historical_data() -> dict:
        source = os.getenv("FLIGHTPULSE_HISTORICAL_SOURCE", "zenodo")
        if source == "zenodo":
            artifact = ZenodoHistoricalConnector(ROOT / "data").download()
            return {"source": source, "bronze_path": str(artifact.path), "month": artifact.month}
        if source == "opensky_rest":
            OpenSkyHistoricalRestConnector().fetch()
        raise ValueError(f"Unsupported historical source: {source}")

    @task
    def validate_bronze(metadata: dict) -> dict:
        path = Path(metadata["bronze_path"])
        if not path.exists() or path.stat().st_size == 0:
            raise ValueError("Bronze artifact is missing or empty")
        return metadata

    @task
    def transform_silver(metadata: dict) -> dict:
        frame = bronze_to_silver(Path(metadata["bronze_path"]), ROOT / "data" / "silver")
        output = ROOT / "data" / "silver" / f"silver_{metadata['month']}.parquet"
        return {**metadata, "silver_path": str(output), "silver_count": len(frame)}

    @task
    def aggregate_gold(metadata: dict) -> dict:
        import pandas as pd

        frame = pd.read_parquet(metadata["silver_path"])
        gold = silver_to_gold(frame, ROOT / "data" / "gold", Path(metadata["silver_path"]))
        return {**metadata, "gold_path": str(ROOT / "data" / "gold" / "traffic_daily.parquet"), "gold_count": len(gold)}

    @task
    def data_quality_checks(metadata: dict) -> dict:
        import pandas as pd

        silver = pd.read_parquet(metadata["silver_path"])
        gold = pd.read_parquet(metadata["gold_path"])
        checks = {
            "silver_non_empty": len(silver) > 0,
            "silver_flight_ids_unique": bool(silver["flight_id"].is_unique),
            "silver_dates_present": bool(silver["observation_date"].notna().all()),
            "silver_coordinates_valid": bool(
                silver["latitude_1"].dropna().between(-90, 90).all()
                and silver["longitude_1"].dropna().between(-180, 180).all()
            ),
            "gold_non_empty": len(gold) > 0,
            "gold_reconciled": int(gold["flights"].sum()) == len(silver),
            "insights_ready": (ROOT / "data" / "gold" / metadata["month"] / "insights.json").is_file(),
            "gold_counts_non_negative": bool((gold["flights"] >= 0).all() and (gold["unique_aircraft"] >= 0).all()),
        }
        if not all(checks.values()):
            raise ValueError(f"Historical data quality checks failed: {checks}")
        return {**metadata, "quality_checks": checks}

    @task
    def export_dashboard_data(metadata: dict) -> dict:
        import pandas as pd

        export_dir = ROOT / "data" / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        export_path = export_dir / "traffic_daily.parquet"
        pd.read_parquet(metadata["gold_path"]).to_parquet(export_path, index=False)
        return {**metadata, "dashboard_export_path": str(export_path)}

    @task
    def load_bigquery(metadata: dict) -> dict:
        if os.getenv("FLIGHTPULSE_BQ_ENABLED", "false").lower() != "true":
            return {**metadata, "bigquery": "disabled"}
        from gcp.bigquery_loader import load_historical_layers

        loaded = load_historical_layers(
            ROOT,
            os.environ["FLIGHTPULSE_GCP_PROJECT"],
            os.getenv("FLIGHTPULSE_BQ_DATASET", "flightpulse"),
            job_prefix=f"flightpulse_{metadata['month']}",
            location=os.getenv("FLIGHTPULSE_BQ_LOCATION", "EU"),
        )
        return {**metadata, "bigquery": loaded}

    @task
    def verify_loaded_data(metadata: dict) -> dict:
        if not Path(metadata["gold_path"]).exists():
            raise ValueError("Gold artifact was not written")
        return {**metadata, "verification_status": "local-file-verified"}

    @task
    def record_pipeline_metrics(metadata: dict) -> None:
        print(json.dumps(metadata, sort_keys=True))

    extracted = extract_historical_data()
    bronze = validate_bronze(extracted)
    silver = transform_silver(bronze)
    gold = aggregate_gold(silver)
    quality = data_quality_checks(gold)
    exported = export_dashboard_data(quality)
    loaded = load_bigquery(exported)
    verified = verify_loaded_data(loaded)
    record_pipeline_metrics(verified)


flight_ingestion_pipeline()
