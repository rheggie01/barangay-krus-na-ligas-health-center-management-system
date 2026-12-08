// Generated mirror of backend/app/data/geographic/knl_street_reference.json.
// Keep both in sync; geographic helper tests enforce parity.
export const STREET_REFERENCE = {
  "status": "DEVELOPMENT_REFERENCES_NOT_LOCALLY_VERIFIED",
  "coordinates": {
    "Angeles St.": [
      14.6449,
      121.0627
    ],
    "Baluyot St.": [
      14.6461,
      121.063
    ],
    "C.P. Garcia": [
      14.6477,
      121.0648
    ],
    "E. Ramos St.": [
      14.64365,
      121.06475
    ],
    "Eugenio St.": [
      14.64555,
      121.0633
    ],
    "Fernando St.": [
      14.64415,
      121.06465
    ],
    "Flores St.": [
      14.6436,
      121.0642
    ],
    "Gonzales St.": [
      14.64455,
      121.06535
    ],
    "Kabaitan": [
      14.64565,
      121.06295
    ],
    "Maginhawa": [
      14.6451,
      121.0661
    ],
    "M. Dela Cruz St.": [
      14.64395,
      121.06385
    ],
    "Manansala St.": [
      14.64475,
      121.06425
    ],
    "P. Francisco St.": [
      14.64465,
      121.0648
    ],
    "Panginiban": [
      14.6458,
      121.0643
    ],
    "Salvador St.": [
      14.64515,
      121.0632
    ],
    "Santos St.": [
      14.64495,
      121.06365
    ],
    "T. Fulgencio St.": [
      14.64375,
      121.06445
    ],
    "Tiburcio St.": [
      14.64425,
      121.0651
    ],
    "Tiburcio Ext.": [
      14.6439,
      121.0655
    ],
    "V. Francisco St.": [
      14.64465,
      121.0629
    ]
  },
  "aliases": {
    "angeles": "Angeles St.",
    "angeles st": "Angeles St.",
    "angeles st.": "Angeles St.",
    "baluyot": "Baluyot St.",
    "baluyot st": "Baluyot St.",
    "baluyot st.": "Baluyot St.",
    "c.p. garcia": "C.P. Garcia",
    "cp garcia": "C.P. Garcia",
    "e ramos": "E. Ramos St.",
    "e ramos st": "E. Ramos St.",
    "e. ramos": "E. Ramos St.",
    "e. ramos st.": "E. Ramos St.",
    "eugenio": "Eugenio St.",
    "eugenio st": "Eugenio St.",
    "eugenio st.": "Eugenio St.",
    "fernando": "Fernando St.",
    "fernando st": "Fernando St.",
    "fernando st.": "Fernando St.",
    "flores": "Flores St.",
    "flores st": "Flores St.",
    "flores st.": "Flores St.",
    "gonzales": "Gonzales St.",
    "gonzales st": "Gonzales St.",
    "gonzales st.": "Gonzales St.",
    "kabaitan": "Kabaitan",
    "m dela cruz": "M. Dela Cruz St.",
    "m dela cruz st": "M. Dela Cruz St.",
    "m. dela cruz": "M. Dela Cruz St.",
    "m. dela cruz st.": "M. Dela Cruz St.",
    "maginhawa": "Maginhawa",
    "maginhawa st": "Maginhawa",
    "maginhawa st.": "Maginhawa",
    "manansala": "Manansala St.",
    "manansala st": "Manansala St.",
    "manansala st.": "Manansala St.",
    "p francisco": "P. Francisco St.",
    "p francisco st": "P. Francisco St.",
    "p. francisco": "P. Francisco St.",
    "p. francisco st.": "P. Francisco St.",
    "panginiban": "Panginiban",
    "panginiban st": "Panginiban",
    "panginiban st.": "Panginiban",
    "salvador": "Salvador St.",
    "salvador st": "Salvador St.",
    "salvador st.": "Salvador St.",
    "santos": "Santos St.",
    "santos st": "Santos St.",
    "santos st.": "Santos St.",
    "t fulgencio": "T. Fulgencio St.",
    "t fulgencio st": "T. Fulgencio St.",
    "t. fulgencio": "T. Fulgencio St.",
    "t. fulgencio st.": "T. Fulgencio St.",
    "tiburcio": "Tiburcio St.",
    "tiburcio ext": "Tiburcio Ext.",
    "tiburcio ext.": "Tiburcio Ext.",
    "tiburcio st": "Tiburcio St.",
    "tiburcio st.": "Tiburcio St.",
    "v francisco": "V. Francisco St.",
    "v francisco st": "V. Francisco St.",
    "v. francisco": "V. Francisco St.",
    "v. francisco st.": "V. Francisco St."
  },
  "registration_only": [
    "Kabalitang St."
  ]
};

export const STREET_COORDINATES = Object.freeze(
  Object.assign(Object.create(null), STREET_REFERENCE.coordinates)
);
const STREET_ALIASES = Object.freeze(
  Object.assign(Object.create(null), STREET_REFERENCE.aliases)
);

export const KRUS_NA_LIGAS_STREETS = Object.freeze([
  ...Object.keys(STREET_COORDINATES),
  ...STREET_REFERENCE.registration_only
].sort((a, b) => a.localeCompare(b, "en")));

export function streetOptionLabel(street) {
  return Object.hasOwn(STREET_COORDINATES, street)
    ? street
    : `${street} (No map reference yet)`;
}

export function normalizeStreet(value = "") {
  const key = String(value ?? "").trim().toLowerCase().replace(/\s+/g, " ");
  if (!key || key === "unknown") return "Unknown";
  return STREET_ALIASES[key] || "Unmapped street";
}
