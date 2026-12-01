OBSERVATION_SCHEMA = [
    {"name": "observation_id", "type": "STRING", "mode": "REQUIRED"},
    {"name": "icao24", "type": "STRING", "mode": "REQUIRED"},
    {"name": "callsign", "type": "STRING", "mode": "NULLABLE"},
    {"name": "origin_country", "type": "STRING", "mode": "NULLABLE"},
    {"name": "latitude", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "longitude", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "baro_altitude", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "velocity", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "on_ground", "type": "BOOL", "mode": "NULLABLE"},
    {"name": "source_observation_time_utc", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "ingestion_time", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "observation_date", "type": "DATE", "mode": "NULLABLE"},
    {"name": "run_id", "type": "STRING", "mode": "REQUIRED"},
]

PIPELINE_RUN_SCHEMA = [
    {"name": "run_id", "type": "STRING", "mode": "REQUIRED"},
    {"name": "started_at", "type": "TIMESTAMP", "mode": "REQUIRED"},
    {"name": "finished_at", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "status", "type": "STRING", "mode": "REQUIRED"},
    {"name": "extracted_count", "type": "INT64", "mode": "NULLABLE"},
    {"name": "transformed_count", "type": "INT64", "mode": "NULLABLE"},
    {"name": "rejected_count", "type": "INT64", "mode": "NULLABLE"},
]

BRONZE_FLIGHT_SCHEMA = [
    {"name": "callsign", "type": "STRING", "mode": "NULLABLE"},
    {"name": "aircraft_uid", "type": "STRING", "mode": "REQUIRED"},
    {"name": "typecode", "type": "STRING", "mode": "NULLABLE"},
    {"name": "origin", "type": "STRING", "mode": "NULLABLE"},
    {"name": "destination", "type": "STRING", "mode": "NULLABLE"},
    {"name": "firstseen", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "lastseen", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "day", "type": "DATE", "mode": "NULLABLE"},
    {"name": "latitude_1", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "longitude_1", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "altitude_1", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "latitude_2", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "longitude_2", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "altitude_2", "type": "FLOAT64", "mode": "NULLABLE"},
]

SILVER_FLIGHT_SCHEMA = [
    {"name": "flight_id", "type": "STRING", "mode": "REQUIRED"},
    {"name": "aircraft_uid", "type": "STRING", "mode": "REQUIRED"},
    {"name": "callsign", "type": "STRING", "mode": "NULLABLE"},
    {"name": "origin", "type": "STRING", "mode": "NULLABLE"},
    {"name": "destination", "type": "STRING", "mode": "NULLABLE"},
    {"name": "firstseen_utc", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "lastseen_utc", "type": "TIMESTAMP", "mode": "NULLABLE"},
    {"name": "duration_seconds", "type": "FLOAT64", "mode": "NULLABLE"},
    {"name": "observation_date", "type": "DATE", "mode": "REQUIRED"},
]

GOLD_TRAFFIC_SCHEMA = [
    {"name": "observation_date", "type": "DATE", "mode": "REQUIRED"},
    {"name": "origin", "type": "STRING", "mode": "NULLABLE"},
    {"name": "destination", "type": "STRING", "mode": "NULLABLE"},
    {"name": "flights", "type": "INT64", "mode": "REQUIRED"},
    {"name": "unique_aircraft", "type": "INT64", "mode": "REQUIRED"},
    {"name": "mean_duration_seconds", "type": "FLOAT64", "mode": "NULLABLE"},
]
