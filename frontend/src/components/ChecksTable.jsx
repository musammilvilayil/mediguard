import { Link } from "react-router";

import { checkName, describeConflicts, formatDay, formatMoment, ROLES } from "../text.js";
import PhotoThumb from "./PhotoThumb.jsx";
import ResultMark from "./ResultMark.jsx";

/**
 * On a phone each row becomes a small block; data-label supplies the missing column heads.
 * `everyone`: the list holds other people's checks too, so it says who made them.
 */
export default function ChecksTable({ items, label, everyone = false }) {
  return (
    <table className="stacking checks">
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
              <PhotoThumb id={item.verification_id} deleted={item.cleared} />
              <Link to={`/checks/${item.verification_id}`}>{checkName(item)}</Link>
              {(item.flagged || item.has_notes) && (
                <span className="aside">
                  {[item.flagged && "Review requested", item.has_notes && "Has notes"].filter(Boolean).join(". ")}
                </span>
              )}
            </th>
            <td>
              <ResultMark status={item.verification_status} />
              <span className="aside">{describeConflicts(item.conflicts)}</span>
            </td>
            <td data-label="Batch" className={item.ocr_batch_number ? "print" : undefined}>
              {item.ocr_batch_number ?? (item.cleared ? "Deleted" : "Not read")}
            </td>
            <td data-label="Expires">
              {formatDay(item.ocr_expiry_date) || (item.cleared ? "Deleted" : "Not read")}
            </td>
            <td data-label="Checked">
              {formatMoment(item.verification_date)}
              {everyone && <span className="aside">by a {ROLES[item.actor_role].toLowerCase()}</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
