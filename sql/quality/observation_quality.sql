SELECT
  COUNT(*) AS observations,
  COUNTIF(icao24 IS NULL) AS missing_icao24,
  COUNTIF(latitude IS NULL OR longitude IS NULL) AS missing_coordinates,
  COUNTIF(latitude < -90 OR latitude > 90) AS invalid_latitudes,
  COUNTIF(longitude < -180 OR longitude > 180) AS invalid_longitudes,
  COUNT(DISTINCT observation_id) AS unique_observations
FROM `flightpulse.aircraft_observations`
WHERE observation_date BETWEEN @start_date AND @end_date;
