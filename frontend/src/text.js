// Words and formats used on more than one screen.

export const RESULTS = {
  APPEARS_GENUINE: { label: "Appears genuine", tone: "genuine" },
  SUSPICIOUS: { label: "Suspicious", tone: "suspicious" },
  UNABLE_TO_VERIFY: { label: "Unable to verify", tone: "unable" },
};

export const ROLES = {
  CONSUMER: "Consumer",
  HEALTHCARE_PROFESSIONAL: "Healthcare professional",
  ADMIN: "Admin",
};

export const REVIEWS = {
  PENDING: "Waiting for review",
  UNDER_REVIEW: "Under review",
  RESOLVED: "Resolved",
  DISMISSED: "Dismissed",
};

export const FIELDS = {
  medicine_name: "Medicine name",
  batch_number: "Batch number",
  manufacturing_date: "Manufactured",
  expiry_date: "Expires",
  composition: "Strength",
  manufacturer: "Manufacturer",
};

export const MATCHES = {
  exact: { label: "Same", tone: "genuine" },
  partial: { label: "Close, not the same", tone: "unable" },
  conflicting: { label: "Different", tone: "suspicious" },
  unavailable: { label: "Not compared", tone: "unable" },
};
export const TONES = Object.fromEntries(Object.entries(MATCHES).map(([status, { tone }]) => [status, tone]));

const DETAILS = {
  medicine_name: "name",
  batch_number: "batch number",
  manufacturing_date: "manufacturing date",
  expiry_date: "expiry date",
  composition: "strength",
  manufacturer: "manufacturer",
};
const list = new Intl.ListFormat("en-GB");

/** ["batch_number", "expiry_date"] becomes "Batch number and expiry date differ". */
export function describeConflicts(fields) {
  if (fields.length === 0) return "";
  const names = list.format(fields.map((field) => DETAILS[field]));
  return `${names[0].toUpperCase()}${names.slice(1)} ${fields.length === 1 ? "differs" : "differ"}`;
}

/** The number to quote for a check, on the page and to a professional. */
export const verificationCode = (id) => `MGV-${String(id).padStart(6, "0")}`;

// --- Codes on packages ---

export const SCANS = {
  VERIFIED_INFORMATION: { label: "Information verified", tone: "genuine" },
  INFORMATION_MISMATCH: { label: "Information mismatch", tone: "suspicious" },
  UNREGISTERED_CODE: { label: "Unregistered code", tone: "unable" },
  UNABLE_TO_VERIFY: { label: "Unable to verify", tone: "unable" },
};

export const SCAN_REVIEWS = { NOT_NEEDED: "Nothing to review", ...REVIEWS };

// --- Expert reviews ---

export const EXPERT_REVIEWS = {
  PENDING: "Pending",
  ASSIGNED: "Assigned",
  IN_REVIEW: "In review",
  RESPONSE_SENT: "Response sent",
  CLOSED: "Closed",
};
export const REVIEW_GROUPS = { pending: "Pending", in_progress: "In progress", completed: "Completed" };

export const OBSERVATIONS = {
  package_observations: "Package observations",
  identified_discrepancies: "Identified discrepancies",
  professional_assessment: "Professional assessment",
  recommendations: "Recommendations or precautions",
  additional_remarks: "Additional remarks",
};

export const APPROVALS = { PENDING: "Waiting for approval", APPROVED: "Approved", REJECTED: "Not approved" };

// --- Rare-disease medicines. Each of these is a fact of its own. ---

export const COUNTRY_APPROVAL = {
  APPROVED_IN_COUNTRY: "Approved in this country",
  INVESTIGATIONAL: "Investigational",
  NOT_APPROVED_IN_SOURCE: "Not approved, according to the source",
  STATUS_UNKNOWN: "Status unknown",
};
export const ORPHAN = { ORPHAN_DESIGNATED: "Orphan designated", STATUS_UNKNOWN: "Status unknown" };
export const MARKETING = { MARKETED: "Marketed", DISCONTINUED: "Discontinued", STATUS_UNKNOWN: "Status unknown" };
export const SUPPLY = {
  SUPPLY_CONFIRMED: "Supply confirmed",
  SUPPLY_NOT_CONFIRMED: "Supply not confirmed",
  STATUS_UNKNOWN: "Status unknown",
};

export const BASES = { APPROVED_LABEL: "Approved label", EDUCATIONAL: "General educational information" };

const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
/** Prices arrive as text, so that no paisa gets lost on the way. */
export const formatMoney = (value) => (value === null || value === undefined ? "" : rupees.format(Number(value)));

const day = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const moment = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

/** For dates without a time, such as an expiry date: "2028-02-29" becomes "29 Feb 2028". */
export const formatDay = (value) => (value ? day.format(new Date(`${value}T00:00:00Z`)) : "");
/** For points in time, shown in the reader's own time zone. */
export const formatMoment = (value) => (value ? moment.format(new Date(value)) : "");

/** What to call a check in a list. Old checks lose the text that was read from their photo. */
export const checkName = (item) =>
  item.ocr_medicine_name ??
  `${verificationCode(item.verification_id)}, ${item.cleared ? "details deleted" : "no name read"}`;

export const isDay = (value) => /^\d{4}-\d{2}-\d{2}$/.test(value ?? "");

export const count = (number, one, many = `${one}s`) => `${number.toLocaleString("en-GB")} ${number === 1 ? one : many}`;

const ago = new Intl.RelativeTimeFormat("en-GB", { numeric: "auto" });

/** "3 days ago", for waits where the exact minute does not matter. */
export function formatWait(value) {
  const minutes = (new Date(value) - Date.now()) / 60_000;
  if (minutes > -60) return ago.format(Math.round(minutes), "minute");
  if (minutes > -60 * 24) return ago.format(Math.round(minutes / 60), "hour");
  return ago.format(Math.round(minutes / (60 * 24)), "day");
}
