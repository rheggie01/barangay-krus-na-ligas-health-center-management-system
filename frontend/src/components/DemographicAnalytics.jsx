import { useEffect, useState } from "react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  PieChart,
  Pie,
  Cell
} from "recharts";

import {
  getDemographicAnalytics
} from "../api/surveillanceApi";

import "../styles/DemographicAnalytics.css";


const DISEASES = {
  DENGUE: "Dengue",
  ARI: "Acute Respiratory Infection",
  ILI: "Influenza-like Illness",
  DIARRHEA_GASTROENTERITIS:
    "Diarrhea / Gastroenteritis"
};

const SHORT_NAMES = {
  DENGUE: "Dengue",
  ARI: "ARI",
  ILI: "ILI",
  DIARRHEA_GASTROENTERITIS: "Gastroenteritis"
};

const COLORS = [
  "#17324f",
  "#0d9488",
  "#d97706",
  "#6366f1"
];

const EMPTY_FILTERS = {
  startDate: "",
  endDate: "",
  diseaseCode: "",
  street: ""
};


function Metric({ label, value, subtitle }) {
  return (
    <div className="hp-demo-metric">
      <span>{label}</span>
      <strong>{value}</strong>
      {subtitle && <small>{subtitle}</small>}
    </div>
  );
}


function ChartPanel({ title, children }) {
  return (
    <div className="hp-demo-chart-card">
      <h3>{title}</h3>
      <div className="hp-demo-chart">
        {children}
      </div>
    </div>
  );
}


export default function DemographicAnalytics({
  streetOptions = [],
  refreshKey = 0
}) {

  const [filters, setFilters] =
    useState({ ...EMPTY_FILTERS });

  const [appliedFilters, setAppliedFilters] =
    useState({ ...EMPTY_FILTERS });

  const [reload, setReload] = useState(0);

  const [data, setData] = useState(null);

  const [knownStreets, setKnownStreets] =
    useState([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [filterError, setFilterError] =
    useState("");


  useEffect(() => {

    let active = true;

    setLoading(true);
    setError("");
    setData(null);

    getDemographicAnalytics(appliedFilters)

      .then(result => {
        if (active) {

          setData(result);

          const returnedStreets = (
            result?.street_distribution || []
          ).map(item => item.street).filter(Boolean);

          setKnownStreets(current => [
            ...new Set([
              ...current,
              ...returnedStreets
            ])
          ]);

        }
      })

      .catch(err => {
        if (!active) return;

        const detail =
          err?.response?.data?.detail;

        setError(
          typeof detail === "string"
            ? detail
            : "Unable to load demographic analytics."
        );
      })

      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };

  }, [appliedFilters, reload, refreshKey]);


  const updateFilter = (event) => {

    const { name, value } = event.target;

    setFilters(current => ({
      ...current,
      [name]: value
    }));

    setFilterError("");
  };


  const applyFilters = (event) => {

    event.preventDefault();

    if (
      filters.startDate &&
      filters.endDate &&
      filters.startDate > filters.endDate
    ) {
      setFilterError(
        "From date cannot be later than To date."
      );
      return;
    }

    setAppliedFilters({ ...filters });
  };


  const clearFilters = () => {
    setFilters({ ...EMPTY_FILTERS });
    setAppliedFilters({ ...EMPTY_FILTERS });
    setFilterError("");
  };


  const total = data?.total_cases ?? 0;

  const ageGroups =
    data?.insights?.highest_case_count_age_groups || [];

  const sexGroups =
    data?.insights?.highest_case_count_sex_groups || [];

  const leadingDiseases =
    data?.insights?.leading_diseases || [];

  const streets = [...new Set([
    ...streetOptions,
    ...knownStreets,
    ...(data?.street_distribution || [])
      .map(item => item.street)
  ].filter(Boolean))].sort();

  const activeDiseases = appliedFilters.diseaseCode
    ? [appliedFilters.diseaseCode]
    : Object.keys(DISEASES);

  const period = [
    appliedFilters.startDate || "Earliest",
    appliedFilters.endDate || "Latest"
  ].join(" to ");


  return (

    <section className="hp-demo">

      <div className="hp-demo-header">
        <div>
          <span className="hp-demo-eyebrow">
            POPULATION HEALTH MONITORING
          </span>

          <h2>Demographic Disease Analytics</h2>

          <p>
            Distribution of validated disease case records
            by age, sex and recorded residential street.
          </p>
        </div>

        <button
          type="button"
          className="app-button app-button-secondary"
          onClick={() => setReload(value => value + 1)}
          disabled={loading}
        >
          Refresh
        </button>
      </div>


      <form
        className="hp-demo-filters"
        onSubmit={applyFilters}
      >

        <label>
          <span>From</span>

          <input
            type="date"
            name="startDate"
            value={filters.startDate}
            onChange={updateFilter}
          />
        </label>

        <label>
          <span>To</span>

          <input
            type="date"
            name="endDate"
            value={filters.endDate}
            onChange={updateFilter}
          />
        </label>

        <label>
          <span>Target Disease</span>

          <select
            name="diseaseCode"
            value={filters.diseaseCode}
            onChange={updateFilter}
          >
            <option value="">
              All Four Target Diseases
            </option>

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
          <span>Residential Street</span>

          <input
            name="street"
            list="hp-demo-street-options"
            value={filters.street}
            onChange={updateFilter}
            placeholder="All streets"
          />

          <datalist id="hp-demo-street-options">
            {streets.map(street => (
              <option
                key={street}
                value={street}
              />
            ))}
          </datalist>
        </label>

        <div className="hp-demo-actions">

          <button
            type="submit"
            className="app-button app-button-primary"
            disabled={loading}
          >
            Apply Filters
          </button>

          <button
            type="button"
            className="app-button app-button-secondary"
            onClick={clearFilters}
            disabled={loading}
          >
            Clear
          </button>

        </div>

      </form>


      {filterError && (
        <div className="hp-demo-error" role="alert">
          {filterError}
        </div>
      )}


      {loading && (
        <div className="hp-demo-empty" role="status">
          Loading demographic analytics...
        </div>
      )}


      {error && !loading && (
        <div className="hp-demo-error" role="alert">
          {error}
        </div>
      )}


      {!loading && !error && data && (

        <>

          <div className="hp-demo-source">

            <strong>
              Source: Validated system records
            </strong>

            <span>
              Period: {period}
            </span>

            <span>
              Disease: {
                DISEASES[appliedFilters.diseaseCode]
                || "All four target diseases"
              }
            </span>

            <span>
              Street: {
                appliedFilters.street || "All streets"
              }
            </span>

          </div>


          <div className="hp-demo-metrics">

            <Metric
              label="Total Validated Cases"
              value={total.toLocaleString()}
            />

            <Metric
              label="Leading Age Group"
              value={ageGroups.join(", ") || "N/A"}
              subtitle="Highest recorded case count"
            />

            <Metric
              label="Leading Sex Group"
              value={sexGroups.join(", ") || "N/A"}
              subtitle="Highest recorded case count"
            />

            <Metric
              label="Leading Disease"
              value={
                leadingDiseases.map(
                  code => SHORT_NAMES[code] || code
                ).join(", ") || "N/A"
              }
            />

          </div>


          {total === 0 ? (

            <div className="hp-demo-empty">
              No validated target disease case records
              match the selected filters.
            </div>

          ) : (

            <>

              <div className="hp-demo-chart-grid">

                <ChartPanel title="Cases by Age Group">

                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <BarChart data={data.age_distribution}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                      />
                      <XAxis dataKey="age_group" />
                      <YAxis allowDecimals={false} />
                      <Tooltip />

                      <Bar
                        dataKey="case_count"
                        name="Validated Cases"
                        fill="#0d9488"
                        radius={[5, 5, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>

                </ChartPanel>


                <ChartPanel title="Cases by Sex">

                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <PieChart>

                      <Pie
                        data={data.sex_distribution}
                        dataKey="case_count"
                        nameKey="sex"
                        innerRadius="50%"
                        outerRadius="78%"
                        paddingAngle={2}
                      >
                        {data.sex_distribution.map(
                          (item, index) => (
                            <Cell
                              key={item.sex}
                              fill={COLORS[index % COLORS.length]}
                            />
                          )
                        )}
                      </Pie>

                      <Tooltip />
                      <Legend />

                    </PieChart>
                  </ResponsiveContainer>

                </ChartPanel>


                <ChartPanel title="Age and Sex Distribution">

                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <BarChart
                      data={data.age_sex_distribution}
                    >

                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                      />

                      <XAxis dataKey="age_group" />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Legend />

                      <Bar
                        dataKey="Male"
                        fill="#17324f"
                      />

                      <Bar
                        dataKey="Female"
                        fill="#0d9488"
                      />

                      <Bar
                        dataKey="Unknown"
                        fill="#94a3b8"
                      />

                    </BarChart>
                  </ResponsiveContainer>

                </ChartPanel>


                <ChartPanel title="Target Disease Distribution">

                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                  >
                    <BarChart
                      data={data.disease_distribution.map(
                        item => ({
                          ...item,
                          label:
                            SHORT_NAMES[item.disease_code]
                        })
                      )}
                    >

                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                      />

                      <XAxis
                        dataKey="label"
                        interval={0}
                        tick={{ fontSize: 11 }}
                      />

                      <YAxis allowDecimals={false} />
                      <Tooltip />

                      <Bar
                        dataKey="case_count"
                        name="Validated Cases"
                        radius={[5, 5, 0, 0]}
                      >
                        {data.disease_distribution.map(
                          (item, index) => (
                            <Cell
                              key={item.disease_code}
                              fill={COLORS[index]}
                            />
                          )
                        )}
                      </Bar>

                    </BarChart>
                  </ResponsiveContainer>

                </ChartPanel>

              </div>


              <ChartPanel title="Disease Comparison by Age Group">

                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <BarChart
                    data={data.disease_age_distribution}
                  >

                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                    />

                    <XAxis dataKey="age_group" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Legend />

                    {activeDiseases.map(code => (
                      <Bar
                        key={code}
                        dataKey={code}
                        name={SHORT_NAMES[code]}
                        fill={
                          COLORS[
                            Object.keys(DISEASES)
                              .indexOf(code)
                          ]
                        }
                      />
                    ))}

                  </BarChart>
                </ResponsiveContainer>

              </ChartPanel>


              <div className="hp-demo-chart-card">

                <h3>Disease Distribution by Sex</h3>

                <div className="hp-demo-table-wrap">

                  <table className="hp-demo-table">

                    <thead>
                      <tr>
                        <th>Disease</th>
                        <th>Male</th>
                        <th>Female</th>
                        <th>Unknown</th>
                        <th>Total</th>
                      </tr>
                    </thead>

                    <tbody>
                      {data.disease_sex_distribution
                        .filter(item =>
                          activeDiseases.includes(
                            item.disease_code
                          )
                        )
                        .map(item => (
                          <tr key={item.disease_code}>
                            <td>{item.disease_name}</td>
                            <td>{item.Male}</td>
                            <td>{item.Female}</td>
                            <td>{item.Unknown}</td>
                            <td>
                              {
                                item.Male +
                                item.Female +
                                item.Unknown
                              }
                            </td>
                          </tr>
                        ))}
                    </tbody>

                  </table>

                </div>

              </div>


              <div className="hp-demo-chart-card">

                <h3>Residential Street Distribution</h3>

                {data.street_distribution.map(item => (

                  <div
                    className="hp-demo-street-row"
                    key={item.street}
                  >

                    <div>
                      <span>{item.street}</span>
                      <strong>{item.case_count}</strong>
                    </div>

                    <div className="hp-demo-track">
                      <div style={{
                        width:
                          `${item.case_count / total * 100}%`
                      }} />
                    </div>

                  </div>

                ))}

              </div>


              <div className="hp-demo-insights">

                <h3>Computed Demographic Insights</h3>

                <p>
                  The selected filters returned
                  {" "}{total} validated case records.
                </p>

                <p>
                  Highest recorded age-group count:
                  {" "}
                  <strong>
                    {ageGroups.join(", ") || "Unavailable"}
                  </strong>.
                </p>

                <p>
                  Highest recorded sex-group count:
                  {" "}
                  <strong>
                    {sexGroups.join(", ") || "Unavailable"}
                  </strong>.
                </p>

                <p>
                  Leading recorded disease:
                  {" "}
                  <strong>
                    {leadingDiseases.map(
                      code => DISEASES[code] || code
                    ).join(", ") || "Unavailable"}
                  </strong>.
                </p>

              </div>

            </>

          )}


          <div className="hp-demo-notice">

            <strong>Data Interpretation Notice</strong>

            <p>{data.notice}</p>

            <p>
              These statistics are descriptive case counts,
              not individual disease predictions.
              For authorized internal use only.
            </p>

          </div>

        </>

      )}

    </section>

  );
}
