import "../styles/ForecastReadiness.css";

const STATUS = {
  OUTDATED: "Outdated Records",
  NO_VALIDATED_RECORDS: "No Validated Records",
  COVERAGE_UNVERIFIED: "Reporting Coverage Unverified"
};

function Metric({ label, value, note }) {

  return (
    <div className="hp-fr-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      {note && <small>{note}</small>}
    </div>
  );

}

export default function ForecastReadiness({ data }) {

  if (!data) return null;

  return (

    <section className="hp-fr">

      <div className="hp-fr-header">

        <span className="hp-fr-kicker">
          DATA QUALITY AND FORECAST READINESS
        </span>

        <h2>Forecasting Data Readiness</h2>

        <p>

          Live database verification of the latest
          validated disease records and reporting gaps.

        </p>

      </div>


      <div className="hp-fr-metrics">

        <Metric
          label="Latest Validated Record"
          value={
            data.latest_validated_record
            || "Unavailable"
          }
        />

        <Metric
          label="Latest Completed Calendar Week"
          value={data.last_completed_week}
          note={`Ends ${data.last_completed_week_end}`}
        />

        <Metric
          label="Weeks Without Target Records"
          value={data.missing_week_count}
          note="Missing records, not zero cases"
        />

        <Metric
          label="Current Operational Forecast"
          value="Unavailable"
          note="Reporting coverage unverified"
        />

      </div>


      <div className="hp-fr-table-wrap">

        <table className="hp-fr-table">

          <thead>
            <tr>
              <th>Target Disease</th>
              <th>Validated Records</th>
              <th>Latest Record</th>
              <th>Missing Weeks</th>
              <th>Data Status</th>
            </tr>
          </thead>

          <tbody>

            {Object.values(data.diseases).map(item => (

              <tr key={item.disease_code}>

                <td>{item.disease_name}</td>

                <td>
                  {item.total_validated_cases
                    .toLocaleString()}
                </td>

                <td>
                  {item.latest_record_date
                    || "Unavailable"}
                </td>

                <td>{item.missing_week_count}</td>

                <td>
                  <span className="hp-fr-status">
                    {STATUS[item.status]
                      || item.status}
                  </span>
                </td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>


      {data.weeks_without_target_records.length > 0 && (

        <div className="hp-fr-gaps">

          <h3>Missing Reporting Weeks</h3>

          <p>
            Week-start dates without validated
            records for any target disease.
          </p>

          <div className="hp-fr-week-list">

            {data.weeks_without_target_records.map(
              week => (

                <span key={week}>
                  {week}
                </span>

              )
            )}

          </div>

        </div>

      )}


      <div className="hp-fr-recommendation">

        <strong>Recommended Action</strong>

        <p>

          Review missing reporting periods and
          complete authorized case validation.
          Confirm reporting coverage and dataset
          provenance before producing a current
          operational forecast.

        </p>

      </div>


      <p className="hp-fr-caption">

        Database checks are refreshed whenever the
        forecast report is requested. Existing
        historical model results remain unchanged.

      </p>

      <p className="hp-fr-caption">
        {data.notice}
      </p>

    </section>

  );

}
