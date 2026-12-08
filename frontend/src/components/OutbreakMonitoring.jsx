import { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend
} from "recharts";

import {
  getOutbreakMonitoring
} from "../api/outbreakApi";

import "../styles/OutbreakMonitoring.css";


const LABELS = {

  ROUTINE_MONITORING:
    "Within Historical Threshold",

  POTENTIAL_ANOMALY:
    "Potential Anomaly",

  REPEATED_ANOMALY:
    "Repeated Anomaly",

  INSUFFICIENT_DATA:
    "Insufficient Data",

  UNVERIFIED_COVERAGE:
    "Unverified Reporting Coverage"

};


function Status({ value }) {

  return (

    <span className={
      "hp-ob-status hp-ob-"
      + String(value || "INSUFFICIENT_DATA")
          .toLowerCase()
    }>

      {LABELS[value] || "Unavailable"}

    </span>

  );

}


function Metric({ label, value, note }) {

  return (

    <div className="hp-ob-metric">

      <span>{label}</span>

      <strong>{value}</strong>

      {note && <small>{note}</small>}

    </div>

  );

}


export default function OutbreakMonitoring({
  refreshKey = 0
}) {

  const [data, setData] = useState(null);

  const [selected, setSelected] =
    useState("DENGUE");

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
    setData(null);

    getOutbreakMonitoring()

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
            : "Unable to load outbreak monitoring."
        );

      })

      .finally(() => {

        if (active) setLoading(false);

      });

    return () => {

      active = false;

    };

  }, [refreshKey, reload]);


  const disease =
    data?.diseases?.[selected];


  const signals = (
    disease?.historical_results || []
  ).filter(
    row => row.is_anomaly === true
  ).slice().reverse();


  return (

    <section className="hp-ob">

      <div className="hp-ob-header">

        <div>

          <span className="hp-ob-kicker">

            EARLY WARNING SYSTEM

          </span>

          <h2>Disease Outbreak Monitoring</h2>

          <p>

            Statistical detection of unusual
            recorded disease occurrences.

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


      <div className="hp-ob-notice">

        <strong>

          Development Surveillance Analysis

        </strong>

        <p>

          Statistical signals are not confirmed outbreaks.
          Operational alerts require verified reporting
          coverage and review by authorized personnel.

        </p>

      </div>


      {loading && (

        <p role="status">

          Loading outbreak monitoring...

        </p>

      )}


      {!loading && error && (

        <div className="hp-ob-error" role="alert">

          {error}

        </div>

      )}


      {!loading && !error && data && disease && (

        <>

          <div className="hp-ob-metrics">

            <Metric
              label="Monitored Diseases"
              value={data.monitored_diseases}
              note="Four target diseases"
            />

            <Metric
              label="Historical Anomaly Signals"
              value={data.total_historical_anomaly_signals}
              note="Retrospective disease-week signals"
            />

            <Metric
              label="Historical Evaluation"
              value={data.historical_evaluation_weeks}
              note="Weeks per disease"
            />

            <Metric
              label="Current Operational Alerts"
              value="Unavailable"
              note="Coverage not verified"
            />

          </div>


          <div className="hp-ob-panel">

            <h3>Current Monitoring Status</h3>

            <p className="hp-ob-caption">

              Latest completed week:
              {" "}{data.latest_completed_week}
              {" to "}
              {data.latest_completed_week_end}.

            </p>

            <div className="hp-ob-table-wrap">

              <table className="hp-ob-table">

                <thead>

                  <tr>

                    <th>Disease</th>
                    <th>Recorded Cases</th>
                    <th>Monitoring Status</th>

                  </tr>

                </thead>

                <tbody>

                  {Object.values(data.diseases).map(item => (

                    <tr key={item.disease_code}>

                      <td>{item.disease_name}</td>

                      <td>

                        {item.current_observed_cases
                          ?? "Not displayed"}

                      </td>

                      <td>

                        <Status value={item.current_status} />

                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

            <p className="hp-ob-caption">

              Not displayed means no recorded count
              or a small count withheld for privacy.
              Missing records do not establish zero
              disease occurrence.

            </p>

          </div>


          <div className="hp-ob-panel">

            <div className="hp-ob-toolbar">

              <h3>Historical Disease Anomaly Analysis</h3>

              <label>

                Target Disease

                <select
                  value={selected}
                  onChange={event =>
                    setSelected(event.target.value)
                  }
                >

                  {Object.values(data.diseases).map(item => (

                    <option
                      key={item.disease_code}
                      value={item.disease_code}
                    >

                      {item.disease_name}

                    </option>

                  ))}

                </select>

              </label>

            </div>


            <div className="hp-ob-metrics">

              <Metric
                label="Evaluable Weeks"
                value={disease.evaluated_weeks}
              />

              <Metric
                label="Historical Anomaly Weeks"
                value={disease.historical_anomaly_weeks}
              />

              <Metric
                label="Repeated Anomaly Weeks"
                value={disease.repeated_anomaly_weeks}
              />

            </div>


            <div className="hp-ob-chart">

              <ResponsiveContainer
                width="100%"
                height="100%"
              >

                <LineChart
                  data={disease.historical_results}
                >

                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                  />

                  <XAxis
                    dataKey="week_start"
                    minTickGap={35}
                    tick={{fontSize: 11}}
                  />

                  <YAxis allowDecimals={false} />

                  <Tooltip />
                  <Legend />

                  <Line
                    dataKey="observed"
                    name="Observed Cases"
                    stroke="#17324f"
                    strokeWidth={2.5}
                    connectNulls={false}
                  />

                  <Line
                    dataKey="expected"
                    name="Historical Mean"
                    stroke="#0d9488"
                    strokeWidth={2}
                    dot={false}
                    connectNulls={false}
                  />

                  <Line
                    dataKey="threshold"
                    name="Statistical Alert Threshold"
                    stroke="#d97706"
                    strokeWidth={2}
                    strokeDasharray="5 4"
                    dot={false}
                    connectNulls={false}
                  />

                </LineChart>

              </ResponsiveContainer>

            </div>

            <p className="hp-ob-caption">

              Historical baseline: comparable weeks
              from the previous two years.

              Alert threshold: historical mean plus
              two standard deviations.

            </p>

          </div>


          <div className="hp-ob-panel">

            <h3>Historical Anomaly Signals</h3>

            {signals.length === 0 ? (

              <p className="hp-ob-caption">

                {disease.evaluated_weeks === 0
                  ? "Insufficient historical observations."
                  : "No threshold exceedances were detected in the evaluable historical weeks."}

              </p>

            ) : (

              <div className="hp-ob-table-wrap">

                <table className="hp-ob-table">

                  <thead>

                    <tr>

                      <th>Week Starting</th>
                      <th>Observed</th>
                      <th>Expected</th>
                      <th>Threshold</th>
                      <th>Signal</th>

                    </tr>

                  </thead>

                  <tbody>

                    {signals.map(row => (

                      <tr key={row.week_start}>

                        <td>{row.week_start}</td>

                        <td>{row.observed}</td>

                        <td>
                          {row.expected?.toFixed(2)}
                        </td>

                        <td>
                          {row.threshold?.toFixed(2)}
                        </td>

                        <td>

                          <Status value={row.status} />

                        </td>

                      </tr>

                    ))}

                  </tbody>

                </table>

              </div>

            )}

          </div>


          <div className="hp-ob-panel">

            <h3>Detection Method and Limitations</h3>

            <p>

              Threshold = Historical Mean + 2 x
              Historical Standard Deviation.

            </p>

            <p>

              Minimum historical baseline:
              {" "}{data.minimum_baseline_observations}
              {" "}comparable weekly observations.

            </p>

            <p>

              Repeated anomaly: threshold exceeded
              during at least two consecutive weeks.

            </p>

            <p>

              Recommended action for a reviewed signal:
              check reporting completeness, duplicate
              records, case validation and geographic
              distribution before escalation.

            </p>

            <p className="hp-ob-caption">

              {data.notice}

            </p>

          </div>

        </>

      )}

    </section>

  );

}
