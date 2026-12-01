# FlightPulse architecture

FlightPulse has two explicit modes:

1. Historical mode uses the real CC-BY Zenodo dataset and is the default deployed data path.
2. Synthetic mode is retained only for deterministic tests and explicit local demos.

The interactive path is `React -> FastAPI -> provider -> response`. The historical batch path is `Zenodo CC-BY flight list -> Airflow -> Bronze compressed source -> Silver normalized Parquet -> Gold aggregates -> BigQuery batch load -> optimized REST exports`.

The OpenSky historical REST connector exists for the authorized path but is disabled by default. The Zenodo connector is enabled by default and uses a bounded monthly window (`202004` unless configured otherwise).

Raw payloads are written to files rather than passed through Airflow XCom. XCom carries only paths and small metadata. This keeps large responses out of the Airflow metadata database.

Cloud provisioning, scheduled live ingestion and deployment are deliberately configuration steps, not assumptions of the local demo.

OpenSky historical REST usage is implemented but disabled by default pending written authorization. The deployed path uses the Zenodo historical dataset and never performs live tracking requests.

The API uses a short process-local snapshot cache to reduce duplicate upstream calls. It is an optimization, not a globally durable rate limiter; public live access needs a durable quota strategy before activation.
