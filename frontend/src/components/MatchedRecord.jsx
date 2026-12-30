import { formatDay } from "../utils/text.js";
import Facts from "./Facts.jsx";

/** The reference record behind the comparison, in full. */
export default function MatchedRecord({ record }) {
  if (!record) {
    return <p className="aside">No batch in the records fits this package, so there was little to compare with.</p>;
  }
  const rows = [
    ["Medicine", record.medicine_name],
    ["Active ingredient", record.generic_name],
    ["Strength and form", [record.strength, record.dosage_form].filter(Boolean).join(", ")],
    ["Manufacturer", [record.manufacturer, record.country].filter(Boolean).join(", ")],
    ["Batch number", record.batch_number],
    ["Manufactured", formatDay(record.manufacturing_date)],
    ["Expires", formatDay(record.expiry_date)],
  ];
  return (
    <section>
      <h2>The record it was compared with</h2>
      <Facts rows={rows} />
    </section>
  );
}
