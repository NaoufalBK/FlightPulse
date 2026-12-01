SELECT
  TIMESTAMP_TRUNC(source_observation_time_utc, HOUR) AS observation_hour,
  COUNT(DISTINCT icao24) AS observed_aircraft
FROM `flightpulse.aircraft_observations`
WHERE observation_date BETWEEN @start_date AND @end_date
GROUP BY observation_hour
ORDER BY observation_hour;
