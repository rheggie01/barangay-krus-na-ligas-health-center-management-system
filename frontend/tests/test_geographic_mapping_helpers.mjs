// Test actual geographic helper source, without rendering Leaflet or React.
// Run: node --test path/to/test_geographic_mapping_helpers.mjs
// Optional environment variable GEOGRAPHIC_MAP_SOURCE overrides source path.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { runInNewContext } from "node:vm";
import test from "node:test";
import assert from "node:assert/strict";
import { STREET_REFERENCE, STREET_COORDINATES, KRUS_NA_LIGAS_STREETS,
  streetOptionLabel, normalizeStreet } from "../src/utils/knlStreetReference.mjs";

const sourcePath = process.env.GEOGRAPHIC_MAP_SOURCE ||
  resolve("src/components/SurveillanceMap.jsx");
const source = readFileSync(sourcePath, "utf8");
const start = source.indexOf("const KRUS_NA_LIGAS_BOUNDS");
const end = source.indexOf("function LegendItem(");
assert.ok(start >= 0 && end > start, "Map helper source markers not found");
const helpers = source.slice(start, end).replace(/\bexport\s+function\s+/g, "function ");
const api = runInNewContext(
  helpers + "\n;({ normalizeStreet, aggregateStreetCases, getCaseCountStyle, STREET_COORDINATES })",
  { normalizeStreet, STREET_COORDINATES }, { timeout: 1000 }
);
const { aggregateStreetCases, getCaseCountStyle } = api;
const row = (street, count, code = "ARI") => ({ street, case_count: count, code, name: code });
const plain = x => JSON.parse(JSON.stringify(x));

test("street aliases and unknown values", () => {
  assert.equal(normalizeStreet("  ANGELES   ST  "), "Angeles St.");
  assert.equal(normalizeStreet(""), "Unknown");
  assert.equal(normalizeStreet("Unknown"), "Unknown");
  assert.equal(normalizeStreet("UNIT 999 FICTIONAL PRIVATE ADDRESS"), "Unmapped street");
});

test("four-case groups suppressed independently", () => {
  assert.equal(aggregateStreetCases([row("Angeles", 4), row("Angeles", 4, "ILI")]).length, 0);
  assert.equal(aggregateStreetCases([row("Angeles", 5)])[0].totalCases, 5);
});

test("invalid counts and non-target diseases excluded", () => {
  assert.equal(aggregateStreetCases([
    row("Angeles", 5.5), row("Angeles", -1), row("Angeles", "bad"),
    row("Angeles", 100, "HIV"), row("Angeles", 100, "HYPERTENSION")
  ]).length, 0);
});

test("eligible alias and disease groups aggregate; ranking by street totals", () => {
  const results = aggregateStreetCases([
    row("Angeles", 5), row("Angeles St.", 7, "DENGUE"),
    row("Baluyot", 10), row("Flores", 10),
    row("Santos", 4, "ILI")
  ]);
  assert.deepEqual(plain(results.map(r => [r.street, r.totalCases])), [
    ["Angeles St.", 12], ["Baluyot St.", 10], ["Flores St.", 10]
  ]);
  assert.deepEqual(plain(results[0].diseases.map(d => [d.code, d.count])), [
    ["DENGUE", 7], ["ARI", 5]
  ]);
});

test("unmapped records have no street reference marker", () => {
  const results = aggregateStreetCases([row("unrecognized", 6), row("", 5)]);
  assert.equal(results.reduce((n, r) => n + r.totalCases, 0), 11);
  assert.equal(results.filter(r => Boolean(STREET_COORDINATES[r.street])).length, 0);
});

for (const [count, label] of [
  [5, "Lower case count"], [9, "Lower case count"],
  [10, "Moderate case count"], [19, "Moderate case count"],
  [20, "Elevated case count"], [49, "Elevated case count"],
  [50, "Higher case count"], [100, "Higher case count"]
]) {
  test(`case-count category ${count}`, () => {
    assert.equal(getCaseCountStyle(count).label, label);
  });
}

test("backend reference and frontend mirror match", () => {
  const backend = JSON.parse(readFileSync(new URL(
    "../../backend/app/data/geographic/knl_street_reference.json", import.meta.url
  ), "utf8"));
  assert.deepEqual(STREET_REFERENCE, backend);
});
test("all 20 mapped references and one unmapped registration option", () => {
  assert.equal(Object.keys(STREET_COORDINATES).length, 20);
  assert.equal(KRUS_NA_LIGAS_STREETS.length, 21);
  assert.equal(new Set(KRUS_NA_LIGAS_STREETS).size, 21);
  for (const name of Object.keys(STREET_COORDINATES)) {
    assert.ok(KRUS_NA_LIGAS_STREETS.includes(name));
    assert.equal(normalizeStreet(name), name);
  }
});
test("unverified Kabalitang option has no invented coordinates", () => {
  assert.ok(KRUS_NA_LIGAS_STREETS.includes("Kabalitang St."));
  assert.match(streetOptionLabel("Kabalitang St."), /No map reference/);
  assert.equal(normalizeStreet("Kabalitang St."), "Unmapped street");
  assert.equal(STREET_COORDINATES["Kabalitang St."], undefined);
});
test("existing Panginiban spelling normalizes to canonical reference", () => {
  assert.equal(normalizeStreet("Panginiban St."), "Panginiban");
  assert.ok(KRUS_NA_LIGAS_STREETS.includes("Panginiban"));
  assert.equal(KRUS_NA_LIGAS_STREETS.includes("Panginiban St."), false);
});
test("prototype names cannot become street labels", () => {
  for (const value of ["__proto__", "constructor", "toString"]) {
    assert.equal(normalizeStreet(value), "Unmapped street");
  }
});
test("patient forms consume same list; existing edit option retained", () => {
  for (const name of ["Patients.jsx", "PatientDetails.jsx"]) {
    const page = readFileSync(new URL(`../src/pages/${name}`, import.meta.url), "utf8");
    assert.match(page, /import \{ KRUS_NA_LIGAS_STREETS, streetOptionLabel \} from/);
    assert.doesNotMatch(page, /const KRUS_NA_LIGAS_STREETS\s*=/);
    assert.match(page, /streetOptionLabel\(street\)/);
    if (name === "PatientDetails.jsx") {
      assert.match(page, /!KRUS_NA_LIGAS_STREETS\.includes\(/);
      assert.match(page, /\{value\} \(Current\)/);
    }
  }
});
