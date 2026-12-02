import "../styles/PredictionExplanation.css";

const SYMPTOMS = new Set([
  "fever", "cough", "runny_nose", "sore_throat",
  "headache", "body_pain", "vomiting", "diarrhea",
  "abdominal_pain", "rash", "nausea", "fatigue",
  "difficulty_breathing", "loss_of_appetite", "chills"
]);

function formatValue(feature, value) {
  if (SYMPTOMS.has(feature)) {
    return Number(value) === 1
      ? "Present"
      : "Not selected";
  }

  if (feature === "sex") {
    return value === "M" ? "Male"
      : value === "F" ? "Female" : value;
  }

  if (feature === "age") return `${value} years`;
  if (feature === "temperature") return `${value} C`;
  if (feature === "heart_rate") return `${value} bpm`;
  if (feature === "respiratory_rate") return `${value}/min`;
  if (feature === "oxygen_saturation") return `${value}%`;

  return String(value ?? "-");
}

export default function PredictionExplanation({
  explanation,
  historical = false
}) {
  if (!explanation) {
    return historical ? (
      <div className="hp-xai-empty">
        No explanation was saved for this analysis.
      </div>
    ) : null;
  }

  const factors = Array.isArray(explanation.factors)
    ? [...explanation.factors].filter(
        item => Number.isFinite(
          Number(item.percentage_point_change)
        )
      )
    : [];

  factors.sort(
    (a, b) =>
      Math.abs(b.percentage_point_change) -
      Math.abs(a.percentage_point_change)
  );

  const maxImpact = Math.max(
    0.0001,
    ...factors.map(
      item => Math.abs(item.percentage_point_change)
    )
  );

  const topFactors = factors.slice(0, 6);

  const demographicFactors = factors.filter(
    item => ["age", "sex"].includes(item.feature)
  );

  const displayed = [
    ...topFactors,
    ...demographicFactors.filter(
      item => !topFactors.some(
        top => top.feature === item.feature
      )
    )
  ];

  function renderFactor(item) {
    const delta = Number(item.percentage_point_change);
    const positive = delta >= 0;

    return (
      <div className="hp-xai-factor" key={item.feature}>
        <div className="hp-xai-factor-header">
          <div>
            <strong>{item.label}</strong>
            <small>
              {formatValue(item.feature, item.current_value)}
              {" vs "}
              {formatValue(item.feature, item.reference_value)}
            </small>
          </div>

          <span className={
            positive ? "hp-xai-positive" : "hp-xai-negative"
          }>
            {positive ? "+" : ""}
            {delta.toFixed(4)} pp
          </span>
        </div>

        <div className="hp-xai-track">
          <div
            className={
              positive
                ? "hp-xai-bar hp-xai-bar-positive"
                : "hp-xai-bar hp-xai-bar-negative"
            }
            style={{
              width: `${Math.abs(delta) / maxImpact * 100}%`
            }}
          />
        </div>
      </div>
    );
  }

  return (
    <section className="hp-xai-panel">
      <div className="hp-xai-heading">
        <span>EXPLAINABLE AI</span>
        <h3>Prediction Factor Analysis</h3>
        <p>Local feature sensitivity analysis</p>
      </div>

      <div className="hp-xai-score">
        <span>Original development model score</span>
        <strong>
          {(Number(explanation.original_model_score) * 100)
            .toFixed(2)}%
        </strong>
      </div>

      <p className="hp-xai-description">
        Each factor shows how the model score differs
        when one input is replaced with its reference value.
        Unselected symptoms are encoded as zero.
      </p>

      <div className="hp-xai-legend">
        <span className="hp-xai-positive">
          + Supports model output
        </span>
        <span className="hp-xai-negative">
          - Reduces model output
        </span>
      </div>

      {displayed.length === 0 && (
        <p>No nonzero sensitivity factors returned.</p>
      )}

      {displayed.map(renderFactor)}

      {factors.length > displayed.length && (
        <details className="hp-xai-more">
          <summary>View all prediction factors</summary>

          {factors.filter(
            item => !displayed.some(
              shown => shown.feature === item.feature
            )
          ).map(renderFactor)}
        </details>
      )}

      <div className="hp-xai-notice">
        <strong>Development use only</strong>
        <p>
          {explanation.notice}
          {" Individual score changes are not additive."}
        </p>
      </div>
    </section>
  );
}
