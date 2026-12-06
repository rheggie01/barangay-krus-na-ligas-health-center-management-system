// Presentation only. Never use these helpers for API payloads or record matching.
export function clinicalDisplay(value) {
  if (value == null || value === "") return "-";
  if (typeof value !== "string") return value;
  return value
    .replace(/SYNTHETIC_DEVELOPMENT_DATA\s*\|\s*TEST RECORD ONLY\s*\|\s*NOT OFFICIAL BARANGAY HEALTH DATA\.?/g, "Demonstration data - not an official health record.")
    .replace(/SYNTHETIC_DEVELOPMENT_DATA\s*\|\s*MOCK_CONDITION_VISIT/g, "Demonstration data - simulated condition visit, not an official health record.")
    .replace(/SYNTHETIC_DEVELOPMENT_DATA/g, "Demonstration data - not an official health record.")
    .replace(/TEST RECORD ONLY\. No real clinical treatment or prescription is represented\./g, "Demonstration only - no real clinical treatment or prescription is represented.");
}
export function contactNameDisplay(value) {
  if (typeof value === "string" && /^Mock Contact for\s+/i.test(value)) {
    return "Demonstration contact (fictional)";
  }
  return value || "-";
}
export function contactNumberDisplay(value) {
  if (typeof value === "string" && /^MOCK-E-\d+$/i.test(value)) {
    return "Not available - demonstration record";
  }
  return value || "-";
}
export function patientCodeDisplay(value) {
  if (typeof value === "string" && /^MOCK-KNL-/i.test(value)) {
    return value.replace(/^MOCK-KNL-/i, "DEMO-KNL-");
  }
  return value;
}
export function modelNoticeDisplay(value) {
  if (typeof value !== "string") return value;
  return value.replace(/\bsynthetic\b/gi, match =>
    match[0] === "S" ? "Simulated" : "simulated"
  );
}
