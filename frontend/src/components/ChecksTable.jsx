import { Link } from "react-router";

import { formatDay, formatMoment } from "../text.js";
import ResultMark from "./ResultMark.jsx";

/** On a phone each row becomes a small block; data-label supplies the missing column heads. */
export default function ChecksTable({ items, label }) {
  return (
    <table className="stacking">
      <caption className="visually-hidden">{label}</caption>
      <thead>
        <tr>
          <th scope="col">Medicine</th>
          <th scope="col">Result</th>
          <th scope="col">Batch</th>
          <th scope="col">Expires</th>
          <th scope="col">Checked</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.verification_id}>
            <th scope="row">
              <Link to={`/checks/${item.verification_id}`}>
                {item.ocr_medicine_name ?? `Check ${item.verification_id} (no name read)`}
              </Link>
              {item.flagged && <span className="aside">Reported</span>}
            </th>
            <td>
              <ResultMark status={item.verification_status} />
            </td>
            <td data-label="Batch">{item.ocr_batch_number ?? "Not read"}</td>
            <td data-label="Expires">{formatDay(item.ocr_expiry_date) || "Not read"}</td>
            <td data-label="Checked">{formatMoment(item.verification_date)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
