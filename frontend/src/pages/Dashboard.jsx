import LiveWeather from "../components/LiveWeather";
import OutbreakMonitoring from "../components/OutbreakMonitoring";
import EnvironmentalAnalytics from "../components/EnvironmentalAnalytics";
import DemographicAnalytics from "../components/DemographicAnalytics";
import {
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  Link,
} from "react-router-dom";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  getDashboardAnalytics,
  getDashboardSummary,
} from "../api/dashboardApi";

import {
  useAuth,
} from "../context/AuthContext";

import {
  hasPermission,
  hasPageAccess,
} from "../utils/permissions";

import "../styles/Dashboard.css";




function formatNumber(
  value
) {
  return Number(
    value || 0
  ).toLocaleString(
    "en-PH"
  );
}


function formatDateTime(
  value
) {
  if (!value) {
    return "â€”";
  }

  const date =
    new Date(value);

  if (
    Number.isNaN(
      date.getTime()
    )
  ) {
    return "â€”";
  }

  return date.toLocaleString(
    "en-PH",
    {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }
  );
}


function formatShortDateTime(
  value
) {
  if (!value) {
    return "â€”";
  }

  const date =
    new Date(value);

  if (
    Number.isNaN(
      date.getTime()
    )
  ) {
    return "â€”";
  }

  return date.toLocaleString(
    "en-PH",
    {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }
  );
}


function shortenLabel(
  value,
  maxLength = 18
) {
  if (!value) {
    return "â€”";
  }

  if (
    value.length <=
    maxLength
  ) {
    return value;
  }

  return (
    value.slice(
      0,
      maxLength - 1
    ) + "â€¦"
  );
}


function getTrendLabel(
  current,
  previous
) {
  const difference =
    Number(current || 0) -
    Number(previous || 0);

  if (difference > 0) {
    return {
      label:
        `+${formatNumber(
          difference
        )} vs previous week`,
      tone: "up",
    };
  }

  if (difference < 0) {
    return {
      label:
        `${formatNumber(
          difference
        )} vs previous week`,
      tone: "down",
    };
  }

  return {
    label:
      "No change vs previous week",
    tone: "flat",
  };
}


function Dashboard() {
  const {
    user,
  } = useAuth();

  const permissions =
    user?.permissions || [];


  const canViewSurveillance =
    hasPermission(
      permissions,
      "SURVEILLANCE_VIEW"
    );

  const canViewForecasts = hasPageAccess(
    user?.roles || [],
    "forecasts"
  );

  const canValidateDiseaseCases =
    (user?.roles || []).includes("DOCTOR") &&
    hasPermission(
      permissions,
      "DISEASE_CASE_VALIDATE"
    );


  const [
    dashboard,
    setDashboard,
  ] = useState(null);

  const [
    analytics,
    setAnalytics,
  ] = useState(null);

  const [
    loading,
    setLoading,
  ] = useState(true);

  const [
    error,
    setError,
  ] = useState("");

  const [
    refreshedAt,
    setRefreshedAt,
  ] = useState(null);


  const loadDashboard =
    async () => {

      try {
        setLoading(true);
        setError("");

        const [
          summaryData,
          analyticsData,
        ] = await Promise.all([
          getDashboardSummary(),
          getDashboardAnalytics(),
        ]);

        setDashboard(
          summaryData
        );

        setAnalytics(
          analyticsData
        );

        setRefreshedAt(
          new Date()
        );

      } catch (err) {
        console.error(err);

        setError(
          err.response?.data
            ?.detail ||
          "Unable to load dashboard."
        );

      } finally {
        setLoading(false);
      }
    };


  useEffect(
    () => {
      loadDashboard();
    },
    []
  );


  const decisionSupport =
    useMemo(
      () => {

        if (
          !dashboard ||
          !analytics
        ) {
          return [];
        }

        const actions = [];




        if (
          canValidateDiseaseCases &&
          Number(
            analytics
              .pending_standard_disease_cases ||
              0
          ) > 0
        ) {
          actions.push(
            {
              severity:
                "attention",
              label:
                "Attention",
              title:
                "Disease cases are awaiting validation",
              message:
                `${formatNumber(
                  analytics
                    .pending_standard_disease_cases
                )} standard disease case(s) are pending validation and are not yet included in surveillance statistics.`,
              to:
                "/surveillance",
              action:
                "Review Pending Cases",
            }
          );
        }


        const risingDisease =
          canViewSurveillance
            ? analytics
                .top_rising_disease
            : null;


        if (risingDisease) {
          actions.push(
            {
              severity:
                "trend",
              label:
                "Trend",
              title:
                "Increasing validated disease activity",
              message:
                `${risingDisease.name} increased from ${formatNumber(
                  risingDisease
                    .previous_count
                )} to ${formatNumber(
                  risingDisease
                    .current_count
                )} validated case(s) compared with the previous week.`,
              to:
                "/surveillance",
              action:
                "View Surveillance",
            }
          );
        }


        if (
          actions.length ===
          0
        ) {
          actions.push(
            {
              severity:
                "stable",
              label:
                "Stable",
              title:
                "No immediate rule-based alerts",
              message:
                "Current dashboard thresholds do not indicate an immediate operational action. Continue routine monitoring.",
              to:
                null,
              action:
                null,
            }
          );
        }


        return actions.slice(
          0,
          4
        );
      },
      [
        dashboard,
        analytics,
        canViewSurveillance,
        canValidateDiseaseCases,
      ]
    );


  if (loading) {
    return (
      <div className="dashboard-state">
        <div className="dashboard-loading-dot" />
        Loading dashboard...
      </div>
    );
  }


  if (error) {
    return (
      <div className="dashboard-state">

        <p>
          {error}
        </p>

        <button
          type="button"
          onClick={
            loadDashboard
          }
          className="dashboard-button"
        >
          Retry
        </button>

      </div>
    );
  }


  if (
    !dashboard ||
    !analytics
  ) {
    return (
      <div className="dashboard-state">
        Dashboard data unavailable.
      </div>
    );
  }


  const validatedCasesThisWeek =
    Number(
      analytics
        .current_week_disease_total ||
        0
    );




  const consultationTrend =
    getTrendLabel(
      dashboard
        .consultations_this_week,
      analytics
        .consultations_previous_week
    );


  const diseaseTrend =
    getTrendLabel(
      analytics
        .current_week_disease_total,
      analytics
        .previous_week_disease_total
    );


  const summaryCards = [
    {
      label:
        "Total Patients",
      value:
        dashboard
          .total_patients,
      note:
        "Registered records",
      tone:
        "neutral",
    },
    {
      label:
        "Consultations Today",
      value:
        dashboard
          .consultations_today,
      note:
        "Recorded today",
      tone:
        "neutral",
    },
    {
      label:
        "Consultations This Week",
      value:
        dashboard
          .consultations_this_week,
      note:
        consultationTrend
          .label,
      tone:
        consultationTrend
          .tone,
    },
  ];


  if (
    canViewSurveillance
  ) {
    summaryCards.push(
      {
        label:
          "Validated Cases This Week",
        value:
          validatedCasesThisWeek,
        note:
          diseaseTrend
            .label,
        tone:
          diseaseTrend
            .tone,
      }
    );
  }




  if (
    canValidateDiseaseCases
  ) {
    summaryCards.push(
      {
        label:
          "Pending Disease Cases",
        value:
          analytics
            .pending_standard_disease_cases,
        note:
          "Awaiting validation",
        tone:
          Number(
            analytics
              .pending_standard_disease_cases ||
              0
          ) > 0
            ? "attention"
            : "flat",
      }
    );
  }


  return (
    <div className="dashboard-page">


      {/* =================================================
          HEADER
      ================================================= */}

      <header className="dashboard-header">

        <div>
          <span className="dashboard-eyebrow">
            HealthPredict+ | Health Center Overview
          </span>

          <h1>
            Dashboard
          </h1>

          <p>
            Community health monitoring,
            demographic disease analytics,
            and operational decision support.
          </p>
        </div>


        <div className="dashboard-header-actions">

          {refreshedAt && (
            <span className="dashboard-refreshed">
              Updated{" "}
              {formatDateTime(
                refreshedAt
              )}
            </span>
          )}

          <button
            type="button"
            onClick={
              loadDashboard
            }
            className="dashboard-button"
          >
            Refresh
          </button>

        </div>

      </header>


      {/* =================================================
          KPI SUMMARY
      ================================================= */}

      <section className="dashboard-kpi-grid">

        {summaryCards.map(
          (card) => (

            <article
              className="dashboard-kpi-card"
              key={
                card.label
              }
            >
              <span className="dashboard-kpi-label">
                {card.label}
              </span>

              <strong className="dashboard-kpi-value">
                {formatNumber(
                  card.value
                )}
              </strong>

              <span
                className={
                  `dashboard-kpi-note dashboard-kpi-note-${card.tone}`
                }
              >
                {card.note}
              </span>
            </article>

          )
        )}

      </section>



      {/* INDEPENDENT CURRENT WEATHER */}

      {canViewSurveillance && (
        <LiveWeather
          compact={canViewForecasts}
          showForecastLink={canViewForecasts}
        />
      )}

      {/* DEMOGRAPHIC DISEASE ANALYTICS */}

      {canViewSurveillance && (
        <div className="dashboard-demographic-section">

          <DemographicAnalytics
            refreshKey={
              refreshedAt?.getTime() || 0
            }
          />

        </div>
      )}



      {canViewSurveillance && !canViewForecasts && (

        <EnvironmentalAnalytics
          refreshKey={
            refreshedAt?.getTime() || 0
          }
        />

      )}



      {canViewSurveillance && !canViewForecasts && (

        <OutbreakMonitoring
          refreshKey={
            refreshedAt?.getTime() || 0
          }
        />

      )}

      {/* =================================================
          PRIMARY CHARTS
      ================================================= */}

      <div className="dashboard-chart-grid">


        {/* CONSULTATION ACTIVITY */}

        <section className="dashboard-panel dashboard-chart-panel">

          <div className="dashboard-panel-header">

            <div>
              <h2>
                Consultation Activity
              </h2>

              <p>
                Daily consultations
                over the last 7 days.
              </p>
            </div>

            <Link
              to="/consultations"
              className="dashboard-link"
            >
              View Consultations
            </Link>

          </div>


          <div className="dashboard-chart">

            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              <LineChart
                data={
                  analytics
                    .consultation_activity_7d
                }
                margin={{
                  top: 8,
                  right: 8,
                  left: -20,
                  bottom: 0,
                }}
              >
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke="#edf1f4"
                />

                <XAxis
                  dataKey="label"
                  tick={{
                    fontSize: 11,
                    fill: "#7b8a99",
                  }}
                  axisLine={false}
                  tickLine={false}
                />

                <YAxis
                  allowDecimals={
                    false
                  }
                  tick={{
                    fontSize: 11,
                    fill: "#7b8a99",
                  }}
                  axisLine={false}
                  tickLine={false}
                />

                <Tooltip
                  cursor={{
                    stroke:
                      "#dfe7ec",
                  }}
                  formatter={
                    (value) => [
                      formatNumber(
                        value
                      ),
                      "Consultations",
                    ]
                  }
                />

                <Line
                  type="monotone"
                  dataKey="count"
                  stroke="#347455"
                  strokeWidth={3}
                  dot={{
                    r: 3,
                    fill:
                      "#347455",
                    strokeWidth: 0,
                  }}
                  activeDot={{
                    r: 5,
                  }}
                />
              </LineChart>
            </ResponsiveContainer>

          </div>

        </section>


        {/* DISEASE CASES */}

        {canViewSurveillance && (
          <section className="dashboard-panel dashboard-chart-panel">

            <div className="dashboard-panel-header">

              <div>
                <h2>
                  Disease Cases This Week
                </h2>

                <p>
                  Top validated
                  general-scope diseases.
                </p>
              </div>

              <Link
                to="/surveillance"
                className="dashboard-link"
              >
                View Surveillance
              </Link>

            </div>


            {analytics
              .disease_cases_top5
              .length === 0 ? (

              <div className="dashboard-chart-empty">
                No validated general
                disease cases recorded
                this week.
              </div>

            ) : (

              <div className="dashboard-chart">

                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <BarChart
                    data={
                      analytics
                        .disease_cases_top5
                        .map(
                          (item) => ({
                            ...item,
                            chart_name:
                              shortenLabel(
                                item.name
                              ),
                          })
                        )
                    }
                    layout="vertical"
                    margin={{
                      top: 4,
                      right: 18,
                      left: 2,
                      bottom: 0,
                    }}
                  >
                    <CartesianGrid
                      strokeDasharray="3 3"
                      horizontal={
                        false
                      }
                      stroke="#edf1f4"
                    />

                    <XAxis
                      type="number"
                      allowDecimals={
                        false
                      }
                      tick={{
                        fontSize: 11,
                        fill: "#7b8a99",
                      }}
                      axisLine={false}
                      tickLine={false}
                    />

                    <YAxis
                      type="category"
                      dataKey="chart_name"
                      width={115}
                      tick={{
                        fontSize: 11,
                        fill: "#5c6d7c",
                      }}
                      axisLine={false}
                      tickLine={false}
                    />

                    <Tooltip
                      formatter={
                        (value) => [
                          formatNumber(
                            value
                          ),
                          "Validated cases",
                        ]
                      }
                      labelFormatter={
                        (
                          label,
                          payload
                        ) =>
                          payload?.[0]
                            ?.payload
                            ?.name ||
                          label
                      }
                    />

                    <Bar
                      dataKey="current_count"
                      fill="#4f8c70"
                      radius={[
                        0,
                        5,
                        5,
                        0,
                      ]}
                      barSize={18}
                    />
                  </BarChart>
                </ResponsiveContainer>

              </div>

            )}

          </section>
        )}

      </div>


      {/* =================================================
          DECISION SUPPORT
      ================================================= */}

      <div className="dashboard-support-grid" style={{ gridTemplateColumns: "1fr" }}>


        {/* DECISION SUPPORT */}

        <section className="dashboard-panel dashboard-decision-panel">

          <div className="dashboard-panel-header">

            <div>
              <span className="dashboard-panel-kicker">
                Fixed Operational Rules
              </span>

              <h2>
                Decision Support
              </h2>

              <p>
                Priority actions generated
                from current system data.
                No generative AI is used.
              </p>
            </div>

          </div>


          <div className="dashboard-decision-list">

            {decisionSupport.map(
              (
                item,
                index
              ) => (

                <article
                  className={
                    `dashboard-decision-item dashboard-decision-${item.severity}`
                  }
                  key={
                    `${item.title}-${index}`
                  }
                >
                  <div className="dashboard-decision-marker" />

                  <div className="dashboard-decision-content">

                    <div className="dashboard-decision-heading">

                      <span className="dashboard-decision-label">
                        {item.label}
                      </span>

                      <strong>
                        {item.title}
                      </strong>

                    </div>

                    <p>
                      {item.message}
                    </p>

                    {item.to && (
                      <Link
                        to={
                          item.to
                        }
                        className="dashboard-decision-link"
                      >
                        {item.action}
                      </Link>
                    )}

                  </div>

                </article>

              )
            )}

          </div>

        </section>



      </div>


      {/* =================================================
          COMPACT OPERATIONAL LISTS
      ================================================= */}

      <div className="dashboard-list-grid" style={{ gridTemplateColumns: "1fr" }}>




        {/* RECENT CONSULTATIONS */}

        <section className="dashboard-panel">

          <div className="dashboard-panel-header">

            <div>
              <h2>
                Recent Consultations
              </h2>

              <p>
                Latest general
                consultation activity.
              </p>
            </div>

            <Link
              to="/consultations"
              className="dashboard-link"
            >
              View All
            </Link>

          </div>


          {dashboard
            .recent_consultations
            .length === 0 ? (

            <div className="dashboard-empty-card">
              No consultations recorded.
            </div>

          ) : (

            <div className="dashboard-compact-list">

              {dashboard
                .recent_consultations
                .slice(
                  0,
                  5
                )
                .map(
                  (item) => (

                    <div
                      className="dashboard-consultation-row"
                      key={
                        item
                          .consultation_id
                      }
                    >
                      <div className="dashboard-consultation-main">

                        <strong>
                          {item.patient_name}
                        </strong>

                        <span>
                          {formatShortDateTime(
                            item
                              .consultation_date
                          )}
                        </span>

                      </div>

                      <span className="dashboard-consultation-diagnosis">
                        {item.diagnosis ||
                          "No diagnosis recorded"}
                      </span>
                    </div>

                  )
                )}

            </div>

          )}

        </section>

      </div>

    </div>
  );
}


export default Dashboard;
