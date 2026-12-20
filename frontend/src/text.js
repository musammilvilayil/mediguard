// Words and formats used on more than one screen.

export const RESULTS = {
  APPEARS_GENUINE: { label: "Appears genuine", tone: "genuine" },
  SUSPICIOUS: { label: "Suspicious", tone: "suspicious" },
  UNABLE_TO_VERIFY: { label: "Unable to verify", tone: "unable" },
};

export const ROLES = {
  CONSUMER: "Consumer",
  PHARMACIST: "Pharmacist",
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
};

export const STAFF = ["PHARMACIST", "HEALTHCARE_PROFESSIONAL", "ADMIN"];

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

export const isDay = (value) => /^\d{4}-\d{2}-\d{2}$/.test(value ?? "");

export const count = (number, one, many = `${one}s`) => `${number.toLocaleString("en-GB")} ${number === 1 ? one : many}`;
