// The parts of the site, for the header, the phone menu and the administration.

const BOTH = ["/", "/login", "/register"];

/** What a page is about: the package in your hand, the records, or the two together. */
export function sideOf(pathname, signedIn) {
  if (pathname === "/" && !signedIn) return "package"; // the first page opens with packages
  if (BOTH.includes(pathname)) return "both";
  return /^\/(medicines|about|admin)|\/prices$/.test(pathname) ? "record" : "package";
}

/** Open to everybody. [address, name, short name for the phone, icon] */
export const TOOLS = [
  ["/check", "AI Verification", "Verify", "check"],
  ["/scan", "QR Scanner", "QR scan", "code"],
  ["/medicines", "Medicine Search", "Search", "search"],
];

/** What each role has on top of the tools and its dashboard. */
export const OWN = {
  CONSUMER: [["/my-reviews", "My Expert Reviews"]],
  HEALTHCARE_PROFESSIONAL: [["/reviews", "Review Requests"]],
  ADMIN: [["/admin", "Administration"]],
};

export const ADMIN_SECTIONS = [
  [
    "People and cases",
    [
      ["/admin/reviews", "Expert reviews"],
      ["/admin/professionals", "Clinician activity"],
      ["/admin/reports", "Flagged reports"],
      ["/admin/checks", "Verifications"],
      ["/admin/users", "Users"],
    ],
  ],
  [
    "Medicine database",
    [
      ["/admin/medicines", "Medicines and batches"],
      ["/admin/ingredients", "Active ingredients"],
      ["/admin/manufacturers", "Manufacturers"],
      ["/admin/information", "Medicine information"],
      ["/admin/prices", "Prices"],
    ],
  ],
  [
    "QR and medicine management",
    [
      ["/admin/qr-codes", "QR codes"],
      ["/admin/qr-scans", "Scans and discrepancies"],
    ],
  ],
  [
    "Rare disease medicines",
    [
      ["/admin/rare-medicines", "Medicines and diseases"],
      ["/admin/country-status", "Status by country"],
      ["/admin/availability", "Supply by country"],
      ["/admin/clinical-trials", "Clinical trials"],
    ],
  ],
  [
    "Sources",
    [
      ["/admin/imports", "Import a file"],
      ["/admin/sources", "Data sources"],
    ],
  ],
  [
    "Analytics and logs",
    [
      ["/admin/analytics", "Analytics"],
      ["/admin/results", "Verification results"],
      ["/admin/activity", "Audit log"],
    ],
  ],
];
