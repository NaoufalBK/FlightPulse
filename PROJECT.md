# FlightPulse

## Description

FlightPulse is a small aviation data platform that collects aircraft state data, transforms it into analytics-ready records, stores it in BigQuery, exposes selected metrics through FastAPI, and presents them in a React dashboard.

The project is a portfolio-quality data-engineering and analytics application. The finished codebase also supports later guided study and technical interview preparation.

## Objectives

- Demonstrate REST, HTTP, Python extraction, transformation, validation, logging, and testing.
- Build an understandable batch ETL workflow and orchestrate it with Airflow.
- Practice BigQuery schemas, SQL analytics, reliability, and cost awareness.
- Expose a small, documented API and connect a dashboard without leaking credentials.
- Produce a reproducible, interview-ready portfolio project.

## Target architecture

Interactive exploration is independent from the historical pipeline:

```text
OpenSky REST API -> FastAPI provider -> React Flight Explorer
OpenSky REST API -> Airflow -> raw JSON -> Pandas -> validation -> BigQuery -> SQL -> FastAPI -> React analytics
```

The first implementation is batch-oriented with a snapshot explorer. Live streaming, real-time alerts, and distributed processing are outside scope.

## Technology stack

- Python, Requests, Pandas, Pytest, structured logging
- Apache Airflow locally through Docker Compose
- Google Cloud BigQuery Sandbox and SQL
- FastAPI with typed request/response models and OpenAPI documentation
- React, TypeScript, Vite and Leaflet for the dashboard
- Git and GitHub for version control; Vercel for a possible frontend deployment

## Data source and cost constraints

OpenSky is the initial candidate because its official REST API provides live airspace state data for research and non-commercial use. The current documentation describes OAuth2 client credentials, token expiry, per-endpoint credit quotas, and `429` responses with retry guidance. It also says that commercial flight schedules and delays are not provided. We will confirm the terms again before extraction code is written.

- [OpenSky API documentation](https://openskynetwork.github.io/opensky-api/)
- [OpenSky REST API, authentication and quotas](https://openskynetwork.github.io/opensky-api/rest.html)
- [BigQuery Sandbox limitations](https://cloud.google.com/bigquery/docs/sandbox)
- [BigQuery pricing and free tier](https://cloud.google.com/bigquery/pricing)
- [Airflow Docker Compose quick start](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose.html)
- [Vercel Hobby plan](https://vercel.com/docs/plans/hobby)

The zero-cost target is a budget constraint, not a guarantee. BigQuery Sandbox currently has a 10 GiB lifetime storage limit, 1 TiB monthly query-processing allowance, automatic 60-day table expiration, and unsupported features including streaming and DML. Vercel Hobby is free for personal/non-commercial use and has usage caps. Local Docker and API usage also consume the learner's machine and provider quotas.

## MVP scope

1. Retrieve a bounded OpenSky state-vector response with timeout, authentication handling, and rate-limit handling.
2. Normalize and validate a small tabular dataset, preserving extraction metadata.
3. Store a reproducible local raw fixture for tests and load a small batch into BigQuery.
4. Schedule the extraction and load with one Airflow DAG running locally.
5. Add idempotency, deduplication, retries, and data-quality checks.
6. Implement a small FastAPI read API for documented SQL-backed metrics.
7. Build a dashboard that distinguishes live, historical, and synthetic data.
8. Document setup, tests, architecture, costs, limitations, and evidence of what was actually implemented.

## Out of scope

Kafka, Spark, Kubernetes, microservices, high-frequency streaming, commercial flight schedules, a production SLA, paid cloud services, and any claim of real-time or global operational coverage.

## Completion criteria

The MVP is complete when a new user can follow the README to run tests, reproduce a local synthetic pipeline with fixtures, understand the BigQuery schema and SQL, import the Airflow DAG locally, call the documented API, view the dashboard, and identify the project's data freshness, licensing, security, and cost limitations. Live OpenSky scheduling and GCP provisioning remain explicit configuration steps.
