import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer
} from "react-leaflet";

import "leaflet/dist/leaflet.css";
import "../styles/SurveillanceMap.css";

// PHASE_36_GEOGRAPHIC

const KRUS_NA_LIGAS_BOUNDS = [
  [
    14.6398,
    121.0578,
  ],
  [
    14.6502,
    121.0702,
  ],
];


// =========================================================
// STREET REFERENCE COORDINATES
// =========================================================
//
// Street-level reference points only.
// These are NOT patient/home coordinates.
//

const STREET_COORDINATES = {
  "Angeles St.": [
    14.64490,
    121.06270,
  ],

  "Baluyot St.": [
    14.64610,
    121.06300,
  ],

  "C.P. Garcia": [
    14.64770,
    121.06480,
  ],

  "E. Ramos St.": [
    14.64365,
    121.06475,
  ],

  "Eugenio St.": [
    14.64555,
    121.06330,
  ],

  "Fernando St.": [
    14.64415,
    121.06465,
  ],

  "Flores St.": [
    14.64360,
    121.06420,
  ],

  "Gonzales St.": [
    14.64455,
    121.06535,
  ],

  "Kabaitan": [
    14.64565,
    121.06295,
  ],

  "Maginhawa": [
    14.64510,
    121.06610,
  ],

  "M. Dela Cruz St.": [
    14.64395,
    121.06385,
  ],

  "Manansala St.": [
    14.64475,
    121.06425,
  ],

  "P. Francisco St.": [
    14.64465,
    121.06480,
  ],

  "Panginiban": [
    14.64580,
    121.06430,
  ],

  "Salvador St.": [
    14.64515,
    121.06320,
  ],

  "Santos St.": [
    14.64495,
    121.06365,
  ],

  "T. Fulgencio St.": [
    14.64375,
    121.06445,
  ],

  "Tiburcio St.": [
    14.64425,
    121.06510,
  ],

  "Tiburcio Ext.": [
    14.64390,
    121.06550,
  ],

  "V. Francisco St.": [
    14.64465,
    121.06290,
  ],
};


// =========================================================
// STREET ALIASES
// =========================================================

const STREET_ALIASES = {
  angeles: "Angeles St.",
  "angeles st": "Angeles St.",
  "angeles st.": "Angeles St.",

  baluyot: "Baluyot St.",
  "baluyot st": "Baluyot St.",
  "baluyot st.": "Baluyot St.",

  "cp garcia": "C.P. Garcia",
  "c.p. garcia": "C.P. Garcia",

  "e ramos": "E. Ramos St.",
  "e. ramos": "E. Ramos St.",
  "e ramos st": "E. Ramos St.",
  "e. ramos st.": "E. Ramos St.",

  eugenio: "Eugenio St.",
  "eugenio st": "Eugenio St.",
  "eugenio st.": "Eugenio St.",

  fernando: "Fernando St.",
  "fernando st": "Fernando St.",
  "fernando st.": "Fernando St.",

  flores: "Flores St.",
  "flores st": "Flores St.",
  "flores st.": "Flores St.",

  gonzales: "Gonzales St.",
  "gonzales st": "Gonzales St.",
  "gonzales st.": "Gonzales St.",

  kabaitan: "Kabaitan",

  maginhawa: "Maginhawa",
  "maginhawa st": "Maginhawa",
  "maginhawa st.": "Maginhawa",

  "m dela cruz": "M. Dela Cruz St.",
  "m. dela cruz": "M. Dela Cruz St.",
  "m dela cruz st": "M. Dela Cruz St.",
  "m. dela cruz st.": "M. Dela Cruz St.",

  manansala: "Manansala St.",
  "manansala st": "Manansala St.",
  "manansala st.": "Manansala St.",

  "p francisco": "P. Francisco St.",
  "p. francisco": "P. Francisco St.",
  "p francisco st": "P. Francisco St.",
  "p. francisco st.": "P. Francisco St.",

  panginiban: "Panginiban",

  salvador: "Salvador St.",
  "salvador st": "Salvador St.",
  "salvador st.": "Salvador St.",

  santos: "Santos St.",
  "santos st": "Santos St.",
  "santos st.": "Santos St.",

  "t fulgencio": "T. Fulgencio St.",
  "t. fulgencio": "T. Fulgencio St.",
  "t fulgencio st": "T. Fulgencio St.",
  "t. fulgencio st.": "T. Fulgencio St.",

  tiburcio: "Tiburcio St.",
  "tiburcio st": "Tiburcio St.",
  "tiburcio st.": "Tiburcio St.",

  "tiburcio ext": "Tiburcio Ext.",
  "tiburcio ext.": "Tiburcio Ext.",

  "v francisco": "V. Francisco St.",
  "v. francisco": "V. Francisco St.",
  "v francisco st": "V. Francisco St.",
  "v. francisco st.": "V. Francisco St.",
};


// =========================================================
// STREET NORMALIZATION
// =========================================================



const TARGET_DISEASES = new Set([
  "DENGUE",
  "ARI",
  "ILI",
  "DIARRHEA_GASTROENTERITIS"
]);

const MIN_DISPLAY_CASES = 5;

const TARGET_DISEASE_LABELS = {
  DENGUE: "Dengue",
  ARI: "Acute Respiratory Infection",
  ILI: "Influenza-like Illness (ILI)",
  DIARRHEA_GASTROENTERITIS:
    "Diarrhea / Gastroenteritis"
};


export function normalizeStreet(value = "") {

  const raw = String(value || "").trim();

  if (!raw || raw.toLowerCase() === "unknown") {
    return "Unknown";
  }

  const key = raw
    .toLowerCase()
    .replace(/\s+/g, " ");

  const alias = STREET_ALIASES[key];

  if (alias) return alias;

  if (
    key === "panginiban st" ||
    key === "panginiban st."
  ) {
    return "Panginiban";
  }

  const reference = Object.keys(
    STREET_COORDINATES
  ).find(name =>
    name.toLowerCase() === key
  );

  return reference || "Unmapped street";
}


export function aggregateStreetCases(
  streetCases = []
) {

  const grouped = new Map();

  for (const item of streetCases) {

    if (!TARGET_DISEASES.has(item.code)) {
      continue;
    }

    const count = Number(item.case_count);

    if (
      !Number.isInteger(count) ||
      count < MIN_DISPLAY_CASES
    ) {
      continue;
    }

    const street = normalizeStreet(item.street);

    if (!grouped.has(street)) {

      grouped.set(street, {
        street,
        totalCases: 0,
        diseases: new Map()
      });

    }

    const group = grouped.get(street);

    group.totalCases += count;

    const existing =
      group.diseases.get(item.code) || {
        code: item.code,
        name: item.name,
        count: 0
      };

    existing.count += count;

    group.diseases.set(
      item.code,
      existing
    );

  }

  return Array.from(grouped.values())

    .map(item => ({
      ...item,

      diseases: Array.from(
        item.diseases.values()
      ).sort((a, b) => b.count - a.count)
    }))

    .sort((a, b) =>
      b.totalCases - a.totalCases ||
      a.street.localeCompare(b.street)
    );

}


function getCaseCountStyle(count) {

  if (count >= 50) {

    return {
      label: "Higher case count",
      color: "#b91c1c",
      fillColor: "#ef4444"
    };

  }

  if (count >= 20) {

    return {
      label: "Elevated case count",
      color: "#c2410c",
      fillColor: "#f97316"
    };

  }

  if (count >= 10) {

    return {
      label: "Moderate case count",
      color: "#a16207",
      fillColor: "#eab308"
    };

  }

  return {
    label: "Lower case count",
    color: "#15803d",
    fillColor: "#22c55e"
  };

}


function LegendItem({ color, label }) {

  return (

    <span className="hp-geo-legend-item">

      <span
        className="hp-geo-legend-dot"
        style={{ background: color }}
      />

      {label}

    </span>

  );

}


function GeoMetric({ label, value }) {

  return (

    <div className="hp-geo-metric">

      <span>{label}</span>

      <strong>{value}</strong>

    </div>

  );

}


export default function SurveillanceMap({
  streetCases = []
}) {

  const groups =
    aggregateStreetCases(streetCases);

  const mapped = groups.filter(
    item => Boolean(
      STREET_COORDINATES[item.street]
    )
  );

  const unmapped = groups.filter(
    item => !STREET_COORDINATES[item.street]
  );

  const mappedCases = mapped.reduce(
    (sum, item) => sum + item.totalCases,
    0
  );

  const unmappedCases = unmapped.reduce(
    (sum, item) => sum + item.totalCases,
    0
  );

  const displayedCases =
    mappedCases + unmappedCases;

  const highest = mapped[0];

  const highestStreets = highest
    ? mapped.filter(
        item =>
          item.totalCases === highest.totalCases
      )
    : [];

  const mappedPercentage = displayedCases
    ? (mappedCases / displayedCases * 100)
    : 0;

  const maxCount = highest?.totalCases || 1;

  return (

    <div className="surveillance-map-shell">

      <div className="hp-geo-intro">

        <span className="hp-geo-kicker">
          GEOGRAPHIC DISEASE ANALYTICS
        </span>

        <h3>Street-Level Case Distribution</h3>

        <p>
          Geographic distribution of validated target
          disease records for the selected reporting
          period and disease filter.
        </p>

      </div>


      <div className="hp-geo-metrics">

        <GeoMetric
          label="Displayed Case Records"
          value={displayedCases.toLocaleString()}
        />

        <GeoMetric
          label="Mapped Case Records"
          value={mappedCases.toLocaleString()}
        />

        <GeoMetric
          label="Mapped Streets"
          value={mapped.length}
        />

        <GeoMetric
          label="Unmapped Case Records"
          value={unmappedCases.toLocaleString()}
        />

      </div>


      <div className="hp-geo-privacy">

        Street markers represent approximate reference
        locations, not patient homes or confirmed
        infection locations. Street-disease groups
        with fewer than five cases are excluded.
        Displayed totals may therefore differ from
        overall surveillance totals.

      </div>


      <MapContainer

        bounds={KRUS_NA_LIGAS_BOUNDS}

        maxBounds={KRUS_NA_LIGAS_BOUNDS}

        maxBoundsViscosity={0.9}

        minZoom={15}

        maxZoom={19}

        scrollWheelZoom={false}

        className="surveillance-map"

      >

        <TileLayer

          attribution="&copy; OpenStreetMap contributors"

          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"

        />


        {mapped.map(item => {

          const level =
            getCaseCountStyle(item.totalCases);

          const radius = Math.min(
            28,
            Math.max(
              9,
              8 + 20 * Math.sqrt(
                item.totalCases / maxCount
              )
            )
          );

          return (

            <CircleMarker

              key={item.street}

              center={
                STREET_COORDINATES[item.street]
              }

              radius={radius}

              pathOptions={{
                color: level.color,
                fillColor: level.fillColor,
                fillOpacity: 0.55,
                weight: 2
              }}

            >

              <Popup>

                <div className="hotspot-popup">

                  <strong className="hotspot-popup-title">
                    {item.street}
                  </strong>

                  <p>
                    Displayed validated cases:
                    {" "}
                    <strong>
                      {item.totalCases}
                    </strong>
                  </p>

                  <p>
                    Category: {level.label}
                  </p>

                  <div className="hotspot-popup-divider" />

                  {Object.entries(
                    TARGET_DISEASE_LABELS
                  ).map(([code, name]) => {

                    const disease = item.diseases.find(
                      entry => entry.code === code
                    );

                    return (

                      <div
                        key={code}
                        className="hotspot-popup-row"
                      >

                        <span>{name}</span>

                        <strong>
                          {disease
                            ? disease.count.toLocaleString()
                            : "Not displayed"}
                        </strong>

                      </div>

                    );

                  })}

                  <p className="hp-geo-popup-note">
                    Not displayed means no eligible records,
                    excluded by the selected filter,
                    or withheld for privacy.
                  </p>

                  <p className="hp-geo-popup-note">
                    Descriptive case counts only.
                    Not a confirmed outbreak.
                  </p>

                </div>

              </Popup>

            </CircleMarker>

          );

        })}

      </MapContainer>


      <div className="surveillance-map-legend">

        <strong>Recorded Case Count</strong>

        <LegendItem
          color="#22c55e"
          label="5-9: Lower"
        />

        <LegendItem
          color="#eab308"
          label="10-19: Moderate"
        />

        <LegendItem
          color="#f97316"
          label="20-49: Elevated"
        />

        <LegendItem
          color="#ef4444"
          label="50+: Higher"
        />

      </div>


      <p className="hp-geo-caption">

        Categories are fixed descriptive development
        thresholds. Marker sizes are relative to the
        largest displayed street count in the selected
        reporting period. Neither represents a
        population-adjusted risk estimate.

      </p>


      {mapped.length === 0 ? (

        <div className="hp-geo-empty">

          No mapped street groups meet the display
          requirements for the selected filters.

        </div>

      ) : (

        <div className="hp-geo-ranking">

          <h3>Top Streets by Displayed Case Count</h3>

          {mapped.slice(0, 5).map((item, index) => (

            <div
              className="hp-geo-ranking-row"
              key={item.street}
            >

              <div className="hp-geo-rank-number">
                {index + 1}
              </div>

              <div className="hp-geo-rank-detail">

                <div className="hp-geo-rank-heading">

                  <strong>{item.street}</strong>

                  <strong>
                    {item.totalCases.toLocaleString()}
                  </strong>

                </div>

                <div className="hp-geo-rank-track">

                  <div style={{
                    width:
                      `${item.totalCases / maxCount * 100}%`,
                    background:
                      getCaseCountStyle(
                        item.totalCases
                      ).fillColor
                  }} />

                </div>

                <small>

                  {item.diseases.map(
                    disease =>
                      `${disease.name}: ${disease.count}`
                  ).join(" | ")}

                </small>

              </div>

            </div>

          ))}

        </div>

      )}


      <div className="hp-geo-insights">

        <h3>Computed Geographic Insights</h3>

        {highest ? (

          <p>

            Highest displayed case count:
            {" "}
            <strong>

              {highestStreets.map(
                item => item.street
              ).join(", ")}

            </strong>
            {" "}
            ({highest.totalCases} case records each).

          </p>

        ) : (

          <p>

            No mapped street ranking is available.

          </p>

        )}

        <p>

          Map coverage:
          {" "}
          <strong>

            {displayedCases
              ? `${mappedPercentage.toFixed(1)}%`
              : "N/A"}

          </strong>
          {" "}
          of displayed case records.

        </p>

        {unmappedCases > 0 && (

          <p>

            Some displayed records have unknown
            or unmatched street references.
            Review street master data before assigning
            them geographic locations.

          </p>

        )}

        <p>

          A higher recorded case count does not
          necessarily mean higher disease risk.
          Population size, reporting completeness
          and reporting period must be considered.

        </p>

      </div>


      <p className="hp-geo-caption">

        Source: validated system disease case records.
        Records may include demonstration data.
        Existing street coordinates require local
        geographic verification before operational use.

      </p>

    </div>

  );

}
