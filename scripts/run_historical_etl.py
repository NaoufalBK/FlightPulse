"""Download the configured Zenodo month and produce local Silver/Gold exports."""

from pathlib import Path

from pipeline.src.historical import ZenodoHistoricalConnector, bronze_to_silver, silver_to_gold


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    artifact = ZenodoHistoricalConnector(ROOT / "data").download()
    silver = bronze_to_silver(artifact.path, ROOT / "data" / "silver")
    path = ROOT / "data" / "silver" / f"silver_{artifact.month}.parquet"
    gold = silver_to_gold(silver, ROOT / "data" / "gold", path)
    print({"bronze": str(artifact.path), "silver_rows": len(silver), "gold_rows": len(gold)})


if __name__ == "__main__":
    main()
