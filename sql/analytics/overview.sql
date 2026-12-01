-- Snapshot metrics. These are observations, not total flight counts.
SELECT
  COUNT(DISTINCT icao24) AS unique_observed_aircraft,
  COUNT(*) AS observations,
  COUNTIF(on_ground = FALSE) AS airborne_observations,
  COUNTIF(on_ground = TRUE) AS ground_observations,
  MAX(source_observation_time_utc) AS latest_observation
FROM `flightpulse.aircraft_observations`
WHERE observation_date BETWEEN @start_date AND @end_date;
