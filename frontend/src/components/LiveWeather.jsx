import { useEffect, useRef, useState } from "react";

import { getLiveWeather } from "../api/environmentalApi";

import { Link } from "react-router-dom";
import "../styles/LiveWeather.css";


const REFRESH_INTERVAL = 30 * 60 * 1000;


function weatherDescription(code) {
  if (code === 0) return "Clear sky";
  if (code === 1) return "Mainly clear";
  if (code === 2) return "Partly cloudy";
  if (code === 3) return "Overcast";
  if ([45, 48].includes(code)) return "Fog";
  if ([51, 53, 55].includes(code)) return "Drizzle";
  if ([56, 57].includes(code)) return "Freezing drizzle";
  if ([61, 63, 65].includes(code)) return "Rain";
  if ([66, 67].includes(code)) return "Freezing rain";
  if ([71, 73, 75, 77].includes(code)) return "Snow";
  if ([80, 81, 82].includes(code)) return "Rain showers";
  if ([85, 86].includes(code)) return "Snow showers";
  if ([95, 96, 99].includes(code)) return "Thunderstorm";

  return "Weather condition unavailable";
}


function formatDate(value) {
  return new Date(`${value}T00:00:00+08:00`)
    .toLocaleDateString("en-PH", {
      weekday: "short",
      month: "short",
      day: "numeric",
      timeZone: "Asia/Manila"
    });
}


function formatTimestamp(value) {
  return new Date(value).toLocaleString("en-PH", {
    timeZone: "Asia/Manila",
    dateStyle: "medium",
    timeStyle: "short"
  });
}


function WeatherMetric({ label, value, description }) {
  return (
    <div className="hp-weather-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{description}</small>
    </div>
  );
}


export default function LiveWeather({
  compact = false,
  showForecastLink = false
}) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refreshRef = useRef(null);

  useEffect(() => {
    let active = true;
    let controller = null;
    let busy = false;

    async function loadWeather(forceRefresh = false) {
      if (!active || busy) return;

      busy = true;
      controller = new AbortController();

      setLoading(true);
      setError("");

      try {
        const result = await getLiveWeather(
          forceRefresh,
          controller.signal
        );

        if (active) {
          setData(result);
        }

      } catch (err) {
        if (!active) return;

        const detail = err?.response?.data?.detail;

        setData(null);

        setError(
          typeof detail === "string"
            ? detail
            : "Weather information is temporarily unavailable."
        );

      } finally {
        busy = false;

        if (active) {
          setLoading(false);
        }
      }
    }

    refreshRef.current = loadWeather;

    loadWeather();

    const timer = window.setInterval(
      () => loadWeather(false),
      REFRESH_INTERVAL
    );

    return () => {
      active = false;
      refreshRef.current = null;
      controller?.abort();
      window.clearInterval(timer);
    };

  }, []);


  const current = data?.current;

  const statusLabel = data?.stale
    ? "Outdated cached data"
    : data?.status === "LIVE"
      ? "Fresh API response"
      : "Recent cached data";


  return (
    <section className={
      compact
        ? "hp-weather hp-weather-compact"
        : "hp-weather"
    }>

      <div className="hp-weather-header">

        <div>
          <span className="hp-weather-kicker">
            ENVIRONMENTAL WEATHER MONITORING
          </span>

          <h3>Current Weather Conditions</h3>

          <p>Barangay Krus na Ligas, Quezon City</p>
        </div>

        <button
          type="button"
          className="app-button app-button-secondary"
          disabled={loading}
          onClick={() => refreshRef.current?.(true)}
        >
          {loading ? "Updating..." : "Refresh Weather"}
        </button>

      </div>


      {loading && (
        <p className="hp-weather-caption" role="status">
          Retrieving weather information...
        </p>
      )}


      {error && (
        <div className="hp-weather-warning" role="alert">
          {error}
          <p>
            Historical analytics are independent of this live weather request.
          </p>
        </div>
      )}


      {data && current && (
        <>

          <div className="hp-weather-status">

            <span className={
              data.stale
                ? "hp-weather-badge hp-weather-badge-stale"
                : "hp-weather-badge"
            }>
              {statusLabel}
            </span>

            <span>
              {weatherDescription(current.weather_code)}
            </span>

          </div>


          {data.stale && (
            <div className="hp-weather-warning" role="alert">
              <strong>Weather update unavailable.</strong>

              <p>
                Displaying the last successfully retrieved weather
                information. These values may no longer reflect
                current conditions.
              </p>
            </div>
          )}


          <div className="hp-weather-metrics">

            <WeatherMetric
              label="Temperature"
              value={`${current.temperature} \u00B0C`}
              description="Near-surface air temperature"
            />

            <WeatherMetric
              label="Relative Humidity"
              value={`${current.humidity}%`}
              description="Relative humidity at 2 meters"
            />

            <WeatherMetric
              label="Precipitation"
              value={`${current.precipitation} mm`}
              description={`Weather interval: ${
                current.interval_seconds
                  ? current.interval_seconds / 60
                  : "Unavailable"
              } minutes`}
            />

            <WeatherMetric
              label="Wind Speed"
              value={`${current.wind_speed} km/h`}
              description="Wind speed at 10 meters"
            />

          </div>


          {!compact && (
          <div className="hp-weather-forecast">

            <h4>7-Day Weather Forecast</h4>

            <div className="hp-weather-table-wrap">

              <table className="hp-weather-table">

                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Condition</th>
                    <th>High</th>
                    <th>Low</th>
                    <th>Precipitation</th>
                    <th>Rain Probability</th>
                  </tr>
                </thead>

                <tbody>

                  {data.forecast.map(day => (
                    <tr key={day.date}>

                      <td>{formatDate(day.date)}</td>

                      <td>
                        {weatherDescription(day.weather_code)}
                      </td>

                      <td>
                        {day.temperature_max} {"\u00B0C"}
                      </td>

                      <td>
                        {day.temperature_min} {"\u00B0C"}
                      </td>

                      <td>{day.precipitation} mm</td>

                      <td>{day.rain_probability}%</td>

                    </tr>
                  ))}

                </tbody>

              </table>

            </div>

          </div>
          )}

          <div className="hp-weather-source">

            <p>
              <strong>Weather data time:</strong>{" "}
              {current.time.replace("T", " ")} (PHT)
            </p>

            <p>
              <strong>Last successful retrieval:</strong>{" "}
              {formatTimestamp(data.fetched_at)}
            </p>

            <p>
              <strong>Reference coordinates:</strong>{" "}
              {data.latitude}, {data.longitude}
            </p>

            <p>
              <strong>Source:</strong>{" "}
              <a
                href="https://open-meteo.com/"
                target="_blank"
                rel="noreferrer"
              >
                Open-Meteo Forecast API
              </a>
            </p>

            <p>
              Automatically checks for updates every 30 minutes
              while this panel is open.
            </p>

          </div>

        </>
      )}


      {compact && showForecastLink && (
        <Link
          to="/forecasts#weather-forecast"
          className="hp-weather-detail-link"
        >
          View Detailed Weather Forecast
        </Link>
      )}

      <div className="hp-weather-notice">

        <strong>Environmental monitoring only</strong>

        <p>
          Weather values are model-based estimates for the study
          area, not on-site barangay sensor measurements.
          Live weather values are not automatically incorporated
          into disease classification or disease forecasting.
          Weather conditions alone do not establish or confirm
          disease outbreaks.
        </p>

      </div>

    </section>
  );
}
