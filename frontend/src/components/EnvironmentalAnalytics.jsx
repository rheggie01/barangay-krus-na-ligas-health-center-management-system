

import { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend
} from "recharts";

import {
  getEnvironmentalAnalytics
} from "../api/environmentalApi";

import "../styles/EnvironmentalAnalytics.css";


const DISEASES = {
  DENGUE: "Dengue",
  ARI: "Acute Respiratory Infection (ARI)",
  ILI: "Influenza-like Illness (ILI)",
  DIARRHEA_GASTROENTERITIS:
    "Diarrhea / Gastroenteritis"
};

const FACTORS = [
  {
    value: "total_rainfall",
    label: "Precipitation",
    unit: "mm"
  },
  {
    value: "avg_temperature",
    label: "Temperature",
    unit: "\u00B0C"
  },
  {
    value: "avg_humidity",
    label: "Relative Humidity",
    unit: "%"
  }
];


function Metric({ label, value, note }) {
  return (
    <div className="hp-env-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{note}</small>
    </div>
  );
}


export default function EnvironmentalAnalytics({
  refreshKey = 0
}) {

  const [period, setPeriod] = useState("all");

  const [startDate, setStartDate] =
    useState("2023-11-01");

  const [endDate, setEndDate] =
    useState("2026-09-30");

  const [customRange, setCustomRange] = useState({
    start_date: "2023-11-01",
    end_date: "2026-09-30"
  });

  const [rangeError, setRangeError] = useState("");

  const [disease, setDisease] =
    useState("DENGUE");

  const [factor, setFactor] =
    useState("total_rainfall");

  const [data, setData] = useState(null);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [reload, setReload] = useState(0);


  useEffect(() => {

    let active = true;

    setLoading(true);
    setError("");
    setData(null);

    const filters = period === "all"
      ? {
          start_date: "2021-01-01",
          end_date: "2026-11-30"
        }
      : period === "custom"
        ? customRange
        : { year: Number(period) };

    getEnvironmentalAnalytics(disease, filters)

      .then(result => {
        if (active) setData(result);
      })

      .catch(err => {

        if (!active) return;

        const detail =
          err?.response?.data?.detail;

        setError(
          typeof detail === "string"
            ? detail
            : "Unable to load environmental analytics."
        );

      })

      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };

  }, [disease, refreshKey, reload, period, customRange]);


  const selectedFactor = FACTORS.find(
    item => item.value === factor
  );

  const strongest = data?.strongest_correlation;


  return (

    <section className="hp-env">



      <div className="hp-env-header">

        <div>

          <span className="hp-env-kicker">
            ENVIRONMENTAL HEALTH ANALYTICS
          </span>

          <h2>Environmental Factor Analytics</h2>

          <p>
            Historical weather and recorded disease
            occurrences for the Krus na Ligas study area.
          </p>

        </div>

        <button
          type="button"
          className="app-button app-button-secondary"
          onClick={() => setReload(v => v + 1)}
          disabled={loading}
        >
          Refresh
        </button>

      </div>


      <div className="hp-env-local-filters">

        <label>
          Historical Dataset Period

          <select
            value={period}
            onChange={event => {
              setRangeError("");
              setPeriod(event.target.value);
            }}
          >
            <option value="all">
              All Available Years (2021-2026)
            </option>

            {[2021, 2022, 2023, 2024, 2025, 2026].map(year => (
              <option key={year} value={String(year)}>
                {year}
                {year === 2026 ? " (Jan-Nov)" : ""}
              </option>
            ))}

            <option value="custom">
              Custom Date Range
            </option>
          </select>
        </label>

        {period === "custom" && (
          <>
            <label>
              Start Date
              <input
                type="date"
                min="2021-01-01"
                max="2026-11-30"
                value={startDate}
                onChange={event =>
                  setStartDate(event.target.value)
                }
              />
            </label>

            <label>
              End Date
              <input
                type="date"
                min="2021-01-01"
                max="2026-11-30"
                value={endDate}
                onChange={event =>
                  setEndDate(event.target.value)
                }
              />
            </label>

            <button
              type="button"
              className="app-button app-button-secondary"
              onClick={() => {
                if (
                  !startDate ||
                  !endDate ||
                  startDate > endDate ||
                  startDate < "2021-01-01" ||
                  endDate > "2026-11-30"
                ) {
                  setRangeError(
                    "Select a valid available date range."
                  );
                  return;
                }

                setRangeError("");

                setCustomRange({
                  start_date: startDate,
                  end_date: endDate
                });
              }}
            >
              Apply Date Range
            </button>
          </>
        )}

        {rangeError && (
          <p role="alert" className="hp-env-error">
            {rangeError}
          </p>
        )}


        <label>

          Target Disease

          <select
            value={disease}
            onChange={event =>
              setDisease(event.target.value)
            }
          >

            {Object.entries(DISEASES).map(
              ([code, name]) => (

                <option key={code} value={code}>
                  {name}
                </option>

              )
            )}

          </select>

        </label>

        <label>

          Environmental Factor

          <select
            value={factor}
            onChange={event =>
              setFactor(event.target.value)
            }
          >

            {FACTORS.map(item => (

              <option
                key={item.value}
                value={item.value}
              >
                {item.label}
              </option>

            ))}

          </select>

        </label>

      </div>


      <div className="hp-env-notice">

        <strong>Development Environmental Analysis</strong>

        <p>
          Weather values are regional ERA5 estimates,
          not on-site barangay sensor measurements.
          Disease records may include demonstration data.
          Results are exploratory and not clinical evidence.
        </p>

      </div>


      {loading && (
        <p role="status">
          Loading environmental analytics...
        </p>
      )}

      {!loading && error && (
        <div className="hp-env-error" role="alert">
          {error}
        </div>
      )}


      {!loading && !error && data && (

        <>

          <div className="hp-env-source">

            <strong>{data.location}</strong>

            <span>{data.period}</span>

            <span>{data.disease_name}</span>

            <span>{data.weather_months} weather months</span>

            <span>{data.sample_size} correlation-eligible months</span>

            <span>{data.weather_days} weather days</span>

            <span>
              {data.excluded_correlation_months}
              {" "}excluded correlation months
            </span>

          </div>


          <div className="hp-env-metrics">

            <Metric
              label="Average Temperature"
              value={`${data.average_temperature} \u00B0C`}
              note="Mean of daily observations"
            />

            <Metric
              label="Accumulated Precipitation"
              value={`${data.total_rainfall.toLocaleString()} mm`}
              note="Selected observation period"
            />

            <Metric
              label="Average Humidity"
              value={`${data.average_humidity}%`}
              note="Mean of daily observations"
            />

            <Metric
              label="Recorded Validated Cases"
              value={
                data.missing_case_months === data.weather_months
                  ? "No records"
                  : data.total_reported_cases.toLocaleString()
              }
              note={data.disease_name}
            />

          </div>


          {data.sample_size === 0 && (
            <div className="hp-env-notice">
              <strong>No correlation-eligible disease observations</strong>
              <p>
                Weather information remains available.
                Missing records do not mean zero cases.
                Partial periods may contain recorded cases
                but remain ineligible for monthly correlation.
              </p>
            </div>
          )}

          <p className="hp-env-caption">
            Recorded disease dates:
            {" "}{data.first_case_date || "Unavailable"}
            {" to "}{data.last_case_date || "Unavailable"}.
            Reporting completeness remains unverified.
          </p>

          <div className="hp-env-chart-card">

            <h3>
              Monthly Disease and Environmental Trends
            </h3>

            <div className="hp-env-chart">

              <ResponsiveContainer
                width="100%"
                height="100%"
              >

                <ComposedChart
                  data={data.monthly_observations}
                >

                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="month"
                    interval={2}
                    tick={{ fontSize: 11 }}
                  />

                  <YAxis
                    yAxisId="cases"
                    allowDecimals={false}
                    width={55}
                  />

                  <YAxis
                    yAxisId="weather"
                    orientation="right"
                    unit={selectedFactor.unit}
                    width={65}
                  />

                  <Tooltip
                    formatter={(value, name) => [
                      value == null
                        ? "Unavailable"
                        : Number(value).toLocaleString(
                            "en-PH",
                            {
                              maximumFractionDigits: 2
                            }
                          ),
                      name
                    ]}
                  />

                  <Legend />

                  <Bar
                    yAxisId="cases"
                    dataKey="cases"
                    name="Recorded Cases"
                    fill="#17324f"
                    radius={[4, 4, 0, 0]}
                  />

                  <Line
                    yAxisId="weather"
                    dataKey={factor}
                    name={selectedFactor.label}
                    stroke="#0d9488"
                    strokeWidth={2.5}
                    dot={{ r: 3 }}
                  />

                </ComposedChart>

              </ResponsiveContainer>

            </div>

            <p className="hp-env-caption">
              Left axis: recorded case counts.
              Right axis: environmental observations.
              Missing case months are not treated as zero.
              Partial months may be displayed for the selected
              period but are excluded from Pearson correlation.
            </p>

          </div>


          <div className="hp-env-chart-card">

            <h3>
              Pearson Correlation Analysis
            </h3>

            <p className="hp-env-caption">

              {data.disease_name}
              {" | "}
              {data.sample_size} correlation-eligible months

            </p>

            {data.correlations.map(item => {

              const r = item.coefficient;

              return (

                <div
                  className="hp-env-correlation"
                  key={item.factor}
                >

                  <div className="hp-env-correlation-label">

                    <strong>{item.label}</strong>

                    <strong>
                      {r == null
                        ? "Unavailable"
                        : r.toFixed(4)}
                    </strong>

                  </div>

                  {r != null && (

                    <div className="hp-env-correlation-track">

                      <div className="hp-env-zero" />

                      <div
                        className="hp-env-correlation-fill"
                        style={{
                          left: r >= 0
                            ? "50%"
                            : `${50 + r * 50}%`,

                          width:
                            `${Math.abs(r) * 50}%`,

                          background: r >= 0
                            ? "#0d9488"
                            : "#d97706"
                        }}
                      />

                    </div>

                  )}

                </div>

              );

            })}

            <div className="hp-env-axis">
              <span>-1</span>
              <span>0</span>
              <span>+1</span>
            </div>

          </div>


          <div className="hp-env-insights">

            <h3>Computed Environmental Insights</h3>

            {strongest ? (

              <p>

                <strong>{strongest.label}</strong>

                {" "}has the largest absolute Pearson
                correlation with recorded cases of

                {" "}{data.disease_name}

                {" "}(r = {
                  strongest.coefficient.toFixed(4)
                }).

              </p>

            ) : (

              <p>
                Insufficient variation or observations
                for correlation analysis.
              </p>

            )}

            {data.peak_case_month && (

              <p>
                Peak correlation-eligible month:
                {" "}
                <strong>
                  {data.peak_case_month.month}
                </strong>
                {" "}
                ({data.peak_case_month.cases} cases).
              </p>

            )}

            <p>
              Weather months without matched case records:
              {" "}{data.missing_case_months}.
            </p>

            <p>
              Association does not establish causation
              or prove that weather improves predictions.
            </p>

          </div>


          <div className="hp-env-model-status">

            <h3>Data Source and Model Status</h3>

            <p>
              Weather source: {data.weather_model}
              {" "}via Open-Meteo
            </p>

            <p>
              Requested coordinates:
              {" "}{data.requested_latitude},
              {" "}{data.requested_longitude}
            </p>

            <p>
              Returned weather grid:
              {" "}{data.grid_latitude},
              {" "}{data.grid_longitude}
            </p>

            <p>
              Disease source: validated system case records.
            </p>

            <p>
              Disease record provenance: Unverified.
            </p>

            <p>
              Historical correlation results do not retrain or automatically update the existing forecasting models.
            </p>

          </div>


          <p className="hp-env-caption">
            {data.notice}
          </p>

          <p className="hp-env-caption">

            Weather source:{" "}

            <a
              href={data.source_url}
              target="_blank"
              rel="noreferrer"
            >
              Open-Meteo Historical Weather API
            </a>

          </p>

        </>

      )}

    </section>

  );
}
