"""Explicit opt-in BigQuery connection check."""

from google.cloud import bigquery


def main() -> None:
    client = bigquery.Client()
    print(f"Connected to BigQuery project: {client.project}")


if __name__ == "__main__":
    main()
