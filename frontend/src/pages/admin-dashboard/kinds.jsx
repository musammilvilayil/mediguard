// The records that all work the same way: a search, a table, and a form to add or change one.
import { Link } from "react-router";

import {
  BASES,
  count,
  COUNTRY_APPROVAL,
  formatDay,
  formatMoment,
  formatMoney,
  MARKETING,
  ORPHAN,
  SUPPLY,
  TRIALS,
} from "../../utils/text.js";

const source = { name: "source_id", label: "Source", pick: "source", required: true };
const link = {
  name: "source_url",
  label: "Link to the source",
  type: "url",
  maxLength: 500,
  placeholder: "https://…",
};
const verified = { name: "last_verified", label: "Checked against the source on", type: "date", hint: "Empty: today" };
const medicine = { name: "medicine_id", label: "Medicine", pick: "medicine", required: true };
const text = (name, label, rows = 3) => ({ name, label, as: "textarea", rows, maxLength: 20000 });
const PRICE_TYPES = { MRP: "Maximum retail price (MRP)", CEILING_PRICE: "Government ceiling price" };
const outdated = ["outdated", "Not checked for a long time"];
const checkedOn = ["Checked", (row) => formatDay(row.last_verified) || "Never"];

export const KINDS = {
  ingredients: {
    title: "Active ingredients",
    intro: "The names that medicines are matched by. Two spellings of one ingredient split its products.",
    one: "ingredient",
    id: "ingredient_id",
    name: (row) => row.name,
    search: "Name",
    columns: [
      ["Medicines", (row) => (row.medicine_count ? count(row.medicine_count, "medicine") : "None")],
      ["Medical information", (row) => (row.has_information ? "Recorded" : "None")],
    ],
    fields: [{ name: "name", label: "Name", required: true, maxLength: 150 }],
  },
  information: {
    path: "medicine-information",
    title: "Medicine information",
    intro: "Uses, precautions and interactions, as the source words them. Write down only what the source says.",
    one: "text",
    id: "information_id",
    name: (row) => row.about,
    search: "Ingredient or medicine",
    states: [outdated],
    columns: [
      ["Kind", (row) => BASES[row.basis]],
      ["Country", (row) => row.jurisdiction ?? "Not recorded"],
      ["Source", (row) => row.source_name],
      checkedOn,
    ],
    start: { basis: "EDUCATIONAL" },
    fields: [
      {
        name: "ingredient_name",
        label: "About the ingredient",
        maxLength: 150,
        hint: "Applies to every medicine with only this ingredient",
      },
      { ...medicine, label: "Or about one medicine", required: false },
      { name: "basis", label: "Kind of text", options: Object.entries(BASES), required: true },
      { name: "jurisdiction", label: "Country of the label", maxLength: 80 },
      { name: "classification", label: "Prescription classification", maxLength: 100 },
      text("uses", "Uses"),
      text("mechanism", "How it works"),
      text("side_effects", "Common side effects"),
      text("precautions", "Precautions"),
      text("contraindications", "Contraindications"),
      text("interactions", "Major interactions"),
      text("storage", "Storage", 2),
      source,
      link,
      { name: "source_reference", label: "Reference in the source", maxLength: 255 },
      { name: "source_updated", label: "Date of the source", type: "date" },
      verified,
    ],
  },
  prices: {
    title: "Prices",
    intro: "A new price keeps the old one as history. A ceiling price is a legal limit and never compared with an MRP.",
    one: "price",
    id: "price_id",
    name: (row) => row.subject,
    search: "Medicine or manufacturer",
    states: [
      ["mrp", "MRP only"],
      ["ceiling", "Ceiling prices only"],
      ["expired", "Expired"],
      outdated,
      ["history", "Earlier prices"],
    ],
    columns: [
      ["Manufacturer", (row) => row.manufacturer ?? "Every manufacturer"],
      ["Kind", (row) => (row.price_type === "MRP" ? "MRP" : "Ceiling price")],
      [
        "Price",
        (row) => (
          <>
            {formatMoney(row.amount)}
            {row.pack_size && <span className="aside">{row.pack_size}</span>}
          </>
        ),
      ],
      [
        "Per unit",
        (row) => (row.unit_price ? `${formatMoney(row.unit_price)}${row.unit_name ? ` per ${row.unit_name}` : ""}` : "Not known"),
      ],
      [
        "Source",
        (row) => (
          <>
            {row.source_name}
            <span className="aside">
              {[
                row.effective_date && `From ${formatDay(row.effective_date)}`,
                row.expired && "Expired",
                !row.is_current && "Replaced",
                row.is_demo && "Demonstration data",
              ]
                .filter(Boolean)
                .join(". ")}
            </span>
          </>
        ),
      ],
      checkedOn,
    ],
    start: { price_type: "MRP" },
    fields: [
      { name: "price_type", label: "Kind of price", options: Object.entries(PRICE_TYPES), required: true },
      { ...medicine, hint: "For a ceiling price: any medicine of that formulation" },
      { name: "amount", label: "Price in rupees", type: "number", min: 0.01, step: 0.01, required: true },
      { name: "pack_size", label: "Pack, such as 10 tablets", maxLength: 50 },
      { name: "units_per_pack", label: "Units in the pack", hint: "Needed for the price of one", type: "number", min: 0.01, step: 0.01 },
      { name: "unit_name", label: "Unit, such as tablet", maxLength: 30 },
      source,
      link,
      { name: "source_reference", label: "Reference in the source", maxLength: 255 },
      { name: "effective_date", label: "In force from", type: "date" },
      { name: "valid_until", label: "Valid until", type: "date" },
      verified,
    ],
  },
  "qr-codes": {
    title: "QR codes",
    intro: "Codes that belong to a medicine, to one batch, or to a single numbered package.",
    one: "code",
    id: "qr_id",
    name: (row) => row.medicine_name,
    search: "Medicine, product number, batch or serial number",
    states: [["inactive", "Withdrawn"]],
    columns: [
      ["Product number", (row) => <Print whole>{row.gtin}</Print>],
      [
        "Batch and serial",
        (row) => (
          <>
            <Print>{row.batch_number}</Print>
            {row.serial_number && <span className="aside">Serial {row.serial_number}</span>}
          </>
        ),
      ],
      [
        "Text of the code",
        (row) => (
          <>
            <Print>{row.gs1_text ?? row.code_text}</Print>
            {row.note && <span className="aside">{row.note}</span>}
          </>
        ),
      ],
      ["Scans", (row) => row.scan_count.toLocaleString("en-GB")],
      ["State", (row) => (row.is_active ? "In use" : "Withdrawn")],
    ],
    start: { is_active: true },
    fields: [
      medicine,
      {
        name: "gtin",
        label: "Product number (GTIN)",
        hint: "8, 12, 13 or 14 digits",
        maxLength: 20,
        inputMode: "numeric",
      },
      { name: "batch_number", label: "Batch number", maxLength: 100, hint: "Must be a batch of this medicine" },
      { name: "serial_number", label: "Serial number", maxLength: 50, hint: "For one numbered package" },
      { name: "code_text", label: "Whole text of the code", maxLength: 500, hint: "Only for a code without a GTIN" },
      { name: "note", label: "Note", maxLength: 255 },
      { name: "is_active", label: "In use. A withdrawn code gives a warning when it is scanned.", tick: true },
    ],
  },
  "rare-medicines": {
    title: "Rare disease medicines",
    intro: "The list in the rare disease section. Approval and supply are kept for each country on their own pages.",
    one: "medicine",
    id: "rare_id",
    name: (row) => <Link to={`/medicines/rare/${row.medicine_id}`}>{row.medicine_name}</Link>,
    plain: (row) => row.medicine_name,
    search: "Medicine, ingredient or disease",
    states: [outdated, ["hidden", "Not shown in the list"]],
    columns: [
      ["Generic name", (row) => row.generic_name],
      ["Manufacturer", (row) => row.manufacturer],
      ["Diseases", (row) => row.associated_diseases],
      ["Source", (row) => row.source_name],
      checkedOn,
    ],
    start: { is_listed: true },
    fields: [
      { name: "medicine_name", label: "Medicine name", required: true, maxLength: 150 },
      {
        name: "generic_name",
        label: "Active ingredients",
        required: true,
        maxLength: 150,
        hint: "Several with + between them",
      },
      { name: "manufacturer", label: "Manufacturer", required: true, maxLength: 150 },
      {
        ...text("associated_diseases", "Rare diseases", 2),
        required: true,
        maxLength: 2000,
        hint: "Gaucher disease (ORPHA:355); Fabry disease (ORPHA:324)",
      },
      { name: "other_brands", label: "Other brand names", maxLength: 255 },
      { name: "dosage_form", label: "Dosage form", maxLength: 50 },
      { name: "route", label: "Route", maxLength: 50 },
      { name: "strength", label: "Strength", maxLength: 50 },
      { name: "therapeutic_category", label: "Therapeutic category", maxLength: 150 },
      { name: "atc_code", label: "ATC code", maxLength: 20 },
      { ...link, name: "official_site", label: "Website of the manufacturer" },
      source,
      link,
      verified,
      { name: "is_listed", label: "Show it in the rare disease section", tick: true },
    ],
  },
  "country-status": {
    title: "Status by country",
    intro: "Approval, orphan designation and marketing are three facts. Record only what the source of each says.",
    one: "record",
    id: "status_id",
    name: (row) => row.medicine_name,
    search: "Medicine or country",
    states: [outdated],
    columns: [
      ["Country", (row) => row.country_name],
      ["Approval", (row) => COUNTRY_APPROVAL[row.approval_status]],
      ["Orphan designation", (row) => ORPHAN[row.orphan_status]],
      ["Marketing", (row) => MARKETING[row.marketing_status]],
      ["Source", (row) => row.source_name],
      checkedOn,
    ],
    start: {
      approval_status: "STATUS_UNKNOWN",
      orphan_status: "STATUS_UNKNOWN",
      marketing_status: "STATUS_UNKNOWN",
    },
    fields: [
      medicine,
      {
        name: "country_code",
        label: "Country code",
        required: true,
        pattern: "[A-Z]{2}",
        maxLength: 2,
        hint: "Two capital letters: IN, US, EU",
      },
      { name: "country_name", label: "Country or region", required: true, maxLength: 80 },
      { name: "approval_status", label: "Approval", options: Object.entries(COUNTRY_APPROVAL), required: true },
      { name: "approval_date", label: "Approved on", type: "date" },
      { name: "authorisation_number", label: "Approval number", maxLength: 100 },
      { name: "regulator", label: "Regulator", maxLength: 150 },
      { name: "product_name", label: "Name in this country", maxLength: 255 },
      { name: "manufacturer", label: "Manufacturer", maxLength: 150 },
      { name: "authorisation_holder", label: "Holder of the approval", maxLength: 150 },
      text("approved_indication", "Approved use, as the source words it"),
      { name: "orphan_status", label: "Orphan designation", options: Object.entries(ORPHAN), required: true },
      { name: "orphan_date", label: "Orphan designated on", type: "date" },
      { ...text("orphan_designation", "What the designation is for", 2), maxLength: 2000 },
      { ...link, name: "orphan_url", label: "Link about the designation" },
      { name: "marketing_status", label: "Marketing", options: Object.entries(MARKETING), required: true },
      { ...link, name: "official_url", label: "Official link" },
      { name: "remarks", label: "Remarks", maxLength: 500 },
      source,
      verified,
    ],
  },
  "clinical-trials": {
    title: "Clinical trials",
    intro: "A trial does not mean that a medicine is approved. Record trials of a registry, with their link.",
    one: "trial",
    id: "trial_id",
    name: (row) => row.medicine_name,
    search: "Medicine or number of the trial",
    states: [outdated],
    columns: [
      ["Number", (row) => row.trial_number],
      ["Trial", (row) => row.title],
      ["Status", (row) => TRIALS[row.trial_status]],
      ["Source", (row) => row.source_name],
      checkedOn,
    ],
    start: { trial_status: "RECRUITING" },
    fields: [
      medicine,
      { name: "trial_number", label: "Number in the registry", required: true, maxLength: 50 },
      { ...text("title", "Title", 2), required: true, maxLength: 500 },
      { name: "trial_status", label: "Status", options: Object.entries(TRIALS), required: true },
      { name: "phase", label: "Phase", maxLength: 50 },
      { name: "conditions", label: "Conditions", maxLength: 500 },
      { name: "sponsor", label: "Sponsor", maxLength: 255 },
      { name: "countries", label: "Countries", maxLength: 1000, hint: "India; United States" },
      { name: "registry_updated", label: "Last changed in the registry", type: "date" },
      source,
      link,
      verified,
    ],
  },
  availability: {
    title: "Supply by country",
    intro: "Confirmed supply needs a source that says so. An approval does not mean that a medicine is delivered.",
    one: "record",
    id: "availability_id",
    name: (row) => row.medicine_name,
    search: "Medicine, distributor or country code",
    states: [outdated],
    columns: [
      ["Country", (row) => row.country_code],
      ["Supply", (row) => SUPPLY[row.supply_status]],
      ["Distributor", (row) => row.distributor ?? "Not recorded"],
      ["Source", (row) => row.source_name],
      checkedOn,
    ],
    start: { supply_status: "SUPPLY_NOT_CONFIRMED" },
    fields: [
      medicine,
      {
        name: "country_code",
        label: "Country code",
        required: true,
        pattern: "[A-Z]{2}",
        maxLength: 2,
        hint: "Two capital letters: IN, US, EU",
      },
      { name: "supply_status", label: "Supply", options: Object.entries(SUPPLY), required: true },
      { name: "distributor", label: "Distributor or importer", maxLength: 255 },
      { name: "distribution_notes", label: "About distribution", maxLength: 500 },
      { name: "procurement", label: "How to obtain it", maxLength: 500 },
      { ...link, name: "patient_support_url", label: "Link to support for patients" },
      source,
      link,
      verified,
    ],
  },
  sources: {
    title: "Data sources",
    intro: "Every record names one of these. Write down under which licence its data may be used.",
    one: "source",
    id: "source_id",
    name: (row) => row.name,
    search: "Name, publisher or code",
    columns: [
      ["Publisher", (row) => row.publisher ?? "Not recorded"],
      ["Licence", (row) => row.licence ?? "Not recorded"],
      ["Last import", (row) => formatMoment(row.last_synced_at) || "Never"],
      ["Data", (row) => (row.is_demo ? "Invented, for demonstration" : "Real")],
    ],
    start: { is_demo: false },
    fields: [
      {
        name: "code",
        label: "Code",
        required: true,
        pattern: "[A-Z0-9_\\-]{2,30}",
        hint: "Capital letters and digits, used in files",
      },
      { name: "name", label: "Name", required: true, maxLength: 150 },
      { name: "publisher", label: "Publisher", maxLength: 150 },
      { ...link, name: "url", label: "Website" },
      { name: "licence", label: "Licence", maxLength: 150 },
      { ...link, name: "licence_url", label: "Link to the licence" },
      { name: "usage_note", label: "What to keep in mind", maxLength: 500 },
      { name: "is_demo", label: "The data is invented, for demonstration", tick: true },
    ],
  },
};

function Print({ children, whole }) {
  return children ? <span className={whole ? "print whole" : "print"}>{children}</span> : <span className="aside">None</span>;
}
