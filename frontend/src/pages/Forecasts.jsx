import LiveWeather from "../components/LiveWeather";
import EnvironmentalAnalytics from "../components/EnvironmentalAnalytics";
import OutbreakMonitoring from "../components/OutbreakMonitoring";
import { useAuth } from "../context/AuthContext";
import { hasPermission } from "../utils/permissions";
import { useLocation } from "react-router-dom";
import ForecastReadiness from "../components/ForecastReadiness";
import { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from "recharts";

import {
  getKNLDevelopmentForecasts
} from "../api/forecastApi";

import "../styles/Forecasts.css";
import "../styles/KNLForecasts.css";


const TARGETS = {
  DENGUE: "Dengue",
  ARI: "Acute Respiratory Infection",
  ILI: "Influenza-like Illness",
  DIARRHEA_GASTROENTERITIS:
    "Diarrhea / Gastroenteritis"
};

const MODEL_NAMES = {
  NAIVE: "Naive",
  SEASONAL_NAIVE: "Seasonal Naive",
  ARIMA: "ARIMA",
  SARIMA: "SARIMA",
  SARIMAX: "SARIMAX"
};

function fmt(value, digits = 2) {

  return value == null
    ? "Unavailable"
    : Number(value).toFixed(digits);
}

function Metric({ label, value, note }) {

  return (
    <div className="knlf-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );
}

function ChartPanel({ title, children, note }) {

  return (

    <section className="knlf-panel">

      <h3>{title}</h3>

      <div className="knlf-chart">
        {children}
      </div>

      {note && (
        <p className="knlf-caption">
          {note}
        </p>
      )}

    </section>

  );

}

export default function Forecasts() {

  const { user } = useAuth();

  const location = useLocation();

  const canViewSurveillance = hasPermission(
    user?.permissions || [],
    "SURVEILLANCE_VIEW"
  );

  useEffect(() => {

    if (
      canViewSurveillance &&
      location.hash === "#weather-forecast"
    ) {
      document.getElementById(
        "weather-forecast"
      )?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    }

  }, [location.hash, canViewSurveillance]);


  const [report, setReport] = useState(null);

  const [selected, setSelected] =
    useState("DENGUE");

  const [split, setSplit] =
    useState("VALIDATION");

  const [metric, setMetric] =
    useState("MAE");

  const [historyWeeks, setHistoryWeeks] =
    useState(52);

  const [loading, setLoading] =
    useState(true);

  const [error, setError] =
    useState("");

  const [reload, setReload] =
    useState(0);

  useEffect(() => {

    let active = true;

    setLoading(true);
    setError("");
    setReport(null);

    getKNLDevelopmentForecasts()

      .then(data => {
        if (active) setReport(data);
      })

      .catch(err => {

        if (!active) return;

        const detail =
          err?.response?.data?.detail;

        setError(
          typeof detail === "string"
            ? detail
            : "Unable to load forecasting results."
        );

      })

      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };

  }, [reload]);

  const disease =
    report?.diseases?.[selected];

  const evaluation = disease?.evaluation;

  const forecast = disease?.forecast;

  const comparison = (
    disease?.model_comparison || []
  ).filter(
    row => row.split === split
  ).map(row => ({
    ...row,
    label: MODEL_NAMES[row.model]
  }));

  const history = (
    disease?.historical_points || []
  ).slice(-historyWeeks);

  const historyChart = [

    ...history.map(row => ({
      week: row.week_start,
      actual: row.case_count
    })),

    ...(forecast
      ? [{
          week: forecast.week_start,
          predicted: forecast.predicted_cases,
          lower: forecast.lower_95,
          upper: forecast.upper_95
        }]
      : [])
  ];

  return (

    <div className="forecasts-page knlf-page">

      <header className="forecasts-header">

        <div>

          <span className="knlf-kicker">
            HEALTHPREDICT+ PREDICTIVE ANALYTICS
          </span>

          <h1>Disease Forecasting</h1>

          <p>
            Comparative time-series evaluation
            and historical development forecasts.
          </p>

        </div>

        <button
          type="button"
          className="app-button app-button-secondary"
          onClick={() => setReload(v => v + 1)}
          disabled={loading}
        >
          Refresh Report
        </button>

      </header>

      {loading && (
        <p role="status">
          Loading forecasting results...
        </p>
      )}

      {error && !loading && (

        <div className="knlf-error" role="alert">
          {error}
        </div>

      )}

      {!loading && !error && report && disease && (

        <>

          <div className="knlf-notice">

            <strong>
              Historical Development Forecast
            </strong>

            <p>{report.notice}</p>

            <p>
              Current operational forecast:
              {" "}Unavailable.
              Latest dataset week:
              {" "}{report.history_end}.
              Refresh reloads the saved report;
              it does not retrain models.
            </p>

          </div>

          <ForecastReadiness
            data={report.data_readiness}
          />

          <div className="knlf-model-grid">

            {Object.entries(
              report.diseases
            ).map(([code, item]) => (

              <button
                type="button"
                key={code}
                className={
                  "knlf-model-card"
                  + (
                    selected === code
                      ? " knlf-selected"
                      : ""
                  )
                }
                onClick={() => setSelected(code)}
              >

                <span>{TARGETS[code]}</span>

                <strong>{item.model_family}</strong>

                <small>
                  Validation-selected model
                </small>

              </button>

            ))}

          </div>

          <section className="knlf-panel">

            <div className="knlf-toolbar">

              <label>

                Target Disease

                <select
                  value={selected}
                  onChange={event =>
                    setSelected(event.target.value)
                  }
                >

                  {Object.entries(TARGETS).map(
                    ([code, name]) => (

                      <option
                        key={code}
                        value={code}
                      >
                        {name}
                      </option>

                    )
                  )}

                </select>

              </label>

              <label>

                Historical Display

                <select
                  value={historyWeeks}
                  onChange={event =>
                    setHistoryWeeks(
                      Number(event.target.value)
                    )
                  }
                >
                  <option value={12}>12 weeks</option>
                  <option value={26}>26 weeks</option>
                  <option value={52}>52 weeks</option>
                  <option value={152}>All history</option>
                </select>

              </label>

            </div>

            <div className="knlf-metrics">

              <Metric
                label="Selected Model"
                value={disease.model_family}
                note="Lowest validation MAE"
              />

              <Metric
                label="Test MAE"
                value={fmt(evaluation.test_MAE, 4)}
                note="23 held-out weeks"
              />

              <Metric
                label="Test RMSE"
                value={fmt(evaluation.test_RMSE, 4)}
                note="Error in case-count units"
              />

              <Metric
                label="Development Forecast"
                value={fmt(forecast.predicted_cases, 1)}
                note={`Week of ${forecast.week_start}`}
              />

            </div>

            <div className="knlf-interval">

              <strong>
                95% model-based prediction interval
              </strong>

              <p>
                {fmt(forecast.lower_95, 1)}
                {" to "}
                {fmt(forecast.upper_95, 1)}
                {" "}cases
              </p>

              <small>
                Historical one-week-ahead forecast.
                Interval coverage has not been
                independently validated.
              </small>

            </div>

          </section>

          <ChartPanel

            title="Historical Counts and Development Forecast"

            note={
              "Forecast origin: "
              + report.history_end
              + ". The forecast is not for the current week."
            }

          >

            <ResponsiveContainer
              width="100%"
              height="100%"
            >

              <LineChart data={historyChart}>

                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="week"
                  minTickGap={35}
                  tick={{ fontSize: 11 }}
                />

                <YAxis allowDecimals={false} />

                <Tooltip />
                <Legend />

                <Line
                  dataKey="actual"
                  name="Recorded Cases"
                  stroke="#17324f"
                  strokeWidth={2}
                  dot={false}
                />

                <Line
                  dataKey="predicted"
                  name="Development Forecast"
                  stroke="#0d9488"
                  dot={{ r: 6 }}
                />

                <Line
                  dataKey="lower"
                  name="Lower 95%"
                  stroke="#64748b"
                  dot={{ r: 4 }}
                />

                <Line
                  dataKey="upper"
                  name="Upper 95%"
                  stroke="#64748b"
                  dot={{ r: 4 }}
                />

              </LineChart>

            </ResponsiveContainer>

          </ChartPanel>

          <ChartPanel

            title="Held-Out Test: Actual vs. Predicted"

            note={
              "Rolling one-week-ahead evaluation. "
              + "Actual observations were added only "
              + "after each prediction."
            }

          >

            <ResponsiveContainer
              width="100%"
              height="100%"
            >

              <LineChart
                data={disease.test_predictions}
              >

                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                />

                <XAxis
                  dataKey="week_start"
                  minTickGap={35}
                  tick={{ fontSize: 11 }}
                />

                <YAxis allowDecimals={false} />

                <Tooltip />
                <Legend />

                <Line
                  dataKey="actual"
                  name="Actual Recorded Cases"
                  stroke="#17324f"
                  strokeWidth={2.5}
                />

                <Line
                  dataKey="predicted"
                  name="Predicted Cases"
                  stroke="#0d9488"
                  strokeWidth={2}
                  strokeDasharray="5 4"
                />

              </LineChart>

            </ResponsiveContainer>

          </ChartPanel>

          <section className="knlf-panel">

            <div className="knlf-toolbar">

              <h3>Comparative Model Evaluation</h3>

              <label>

                Evaluation Period

                <select
                  value={split}
                  onChange={event =>
                    setSplit(event.target.value)
                  }
                >
                  <option value="VALIDATION">
                    Validation
                  </option>
                  <option value="TEST">
                    Held-out Test
                  </option>
                </select>

              </label>

              <label>

                Error Metric

                <select
                  value={metric}
                  onChange={event =>
                    setMetric(event.target.value)
                  }
                >
                  <option value="MAE">MAE</option>
                  <option value="RMSE">RMSE</option>
                </select>

              </label>

            </div>

            <div className="knlf-chart">

              <ResponsiveContainer
                width="100%"
                height="100%"
              >

                <BarChart data={comparison}>

                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="label"
                    interval={0}
                    tick={{ fontSize: 11 }}
                  />

                  <YAxis />

                  <Tooltip />

                  <Bar
                    dataKey={metric}
                    fill="#0d9488"
                    radius={[5, 5, 0, 0]}
                  />

                </BarChart>

              </ResponsiveContainer>

            </div>

            <div className="knlf-table-wrap">

              <table className="knlf-table">

                <thead>
                  <tr>
                    <th>Model</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>Selection</th>
                  </tr>
                </thead>

                <tbody>

                  {comparison.map(row => (

                    <tr key={row.model}>

                      <td>{row.label}</td>

                      <td>{fmt(row.MAE, 4)}</td>

                      <td>{fmt(row.RMSE, 4)}</td>

                      <td>
                        {row.model === disease.model_family
                          ? "Selected by validation"
                          : "Compared"}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

            <p className="knlf-caption">

              Model selection uses validation MAE
              with RMSE as the tie-breaker.
              Test results do not change the selection.

            </p>

          </section>

          <section className="knlf-panel">

            <h3>Model Specification</h3>

            <p>
              Model: <strong>{disease.model_family}</strong>
            </p>

            <p>
              Order: ({disease.configuration.order.join(", ")})
            </p>

            <p>
              Seasonal order:
              {" "}
              ({disease.configuration.seasonal_order.join(", ")})
            </p>

            <p>
              Final model training:
              {" "}{report.training_rows} weekly observations.
            </p>

            <h3>Environmental Factor Integration</h3>

            {disease.uses_weather ? (

              <>

                <p>
                  SARIMAX uses the previous week's
                  environmental observations.
                </p>

                <div className="knlf-metrics">

                  <Metric
                    label="Previous-week Temperature"
                    value={
                      fmt(
                        forecast.weather_inputs.avg_temperature
                      ) + " \u00B0C"
                    }
                  />

                  <Metric
                    label="Previous-week Precipitation"
                    value={
                      fmt(
                        forecast.weather_inputs.total_precipitation
                      ) + " mm"
                    }
                  />

                  <Metric
                    label="Previous-week Relative Humidity"
                    value={
                      fmt(
                        forecast.weather_inputs.avg_humidity
                      ) + "%"
                    }
                  />

                </div>

              </>

            ) : (

              <p>
                The selected model uses historical case
                counts without weather inputs.
                Environmental variables were evaluated
                through the SARIMAX candidate but that
                candidate was not selected for this disease.
              </p>

            )}

          </section>

          <section className="knlf-panel">

            <h3>Dataset and Evaluation Information</h3>

            <div className="knlf-metrics">

              <Metric
                label="Training"
                value={report.evaluation_training_weeks}
                note="Weeks"
              />

              <Metric
                label="Validation"
                value={report.evaluation_validation_weeks}
                note="Weeks"
              />

              <Metric
                label="Testing"
                value={report.evaluation_testing_weeks}
                note="Weeks"
              />

              <Metric
                label="Forecast Horizon"
                value="1 week"
                note="Evaluated horizon"
              />

            </div>

            <p>
              Historical dataset:
              {" "}{report.history_start}
              {" to "}{report.history_end}.
            </p>

            <p>
              Disease source: Existing system case records.
              Provenance and reporting completeness unverified.
            </p>

            <p>
              Environmental source: ECMWF ERA5
              historical weather estimates.
            </p>

            <p className="knlf-caption">
              Forecasts support technical development
              and research demonstration only.
            </p>

          </section>

        </>

      )}


      {canViewSurveillance && (
        <>

          <OutbreakMonitoring
            refreshKey={reload}
          />

          <section id="weather-forecast">
            <LiveWeather />
          </section>

          <EnvironmentalAnalytics
            refreshKey={reload}
          />

        </>
      )}

    </div>

  );
}
