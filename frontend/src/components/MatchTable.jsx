import { FIELDS, formatDay, isDay } from "../text.js";
import { ToneIcon } from "./ResultMark.jsx";

const MATCHES = {
  exact: { label: "Same", tone: "genuine" },
  partial: { label: "Close, not the same", tone: "unable" },
  conflicting: { label: "Different", tone: "suspicious" },
  unavailable: { label: "Not compared", tone: "unable" },
};

/** What is printed on the package next to what the records say. */
export default function MatchTable({ fields }) {
  return (
    <table className="match-table">
      <caption className="visually-hidden">Package and record, compared</caption>
      <thead>
        <tr>
          <th scope="col">Detail</th>
          <th scope="col">On the package</th>
          <th scope="col">In the records</th>
          <th scope="col">Comparison</th>
        </tr>
      </thead>
      <tbody>
        {fields.map(({ field, status, read, reference, note }) => (
          <tr key={field} data-status={status}>
            <th scope="row">{FIELDS[field]}</th>
            <td data-label="On the package" className="value">
              {read ?? <span className="none">Not read</span>}
            </td>
            <td data-label="In the records" className="value">
              {isDay(reference) ? formatDay(reference) : (reference ?? <span className="none">No record</span>)}
            </td>
            <td className="verdict">
              <span className="result-mark">
                <ToneIcon tone={MATCHES[status].tone} />
                {MATCHES[status].label}
              </span>
              <p>{note}</p>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
