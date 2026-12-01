# FlightPulse learning guide

Study the completed project in this order:

1. `flightpulse/opensky.py`: Requests, OAuth2, token expiry, timeouts and bounded retries.
2. `backend/app/schemas.py`: Pydantic validation at the HTTP boundary.
3. `backend/app/providers/`: provider separation and demo/live behavior.
4. `backend/app/main.py`: FastAPI routes and response models.
5. `pipeline/src/transform.py`: indexed state vectors, missing values and derived fields.
6. `pipeline/src/validate.py` and `pipeline/tests/`: data-quality checks and fixtures.
7. `airflow/dags/flight_ingestion_pipeline.py`: TaskFlow, dependencies and file-based handoffs.
8. `gcp/` and `sql/`: optional BigQuery contracts and bounded analytics.
9. `frontend/src/`: React state, map rendering and API inspection.

Useful commands:

```powershell
python -m scripts.run_synthetic_etl
uvicorn backend.app.main:app --reload --port 8000
cd frontend; npm install; npm run dev
```

The first study exercise is to add one mocked OpenSky client test without making a live request.
