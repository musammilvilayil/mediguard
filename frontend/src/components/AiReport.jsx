import { formatDay, formatMoment, RESULTS, verificationCode } from "../utils/text.js";
import Comparison from "./Comparison.jsx";
import Facts from "./Facts.jsx";
import Findings from "./Findings.jsx";
import HowChecked from "./HowChecked.jsx";
import MatchedRecord from "./MatchedRecord.jsx";
import { ToneIcon } from "./ResultMark.jsx";

export const reportFields = (report) => [...report.fields, ...report.other_fields.filter((field) => field.read)];

/** What the package says, for the person who looks at the photo next to it. */
export function PackageFacts({ report }) {
  const read = Object.fromEntries(
    [...report.fields, ...report.other_fields].map((field) => [field.field, field.read]),
  );
  const print = (value) => value && <span className="print">{value}</span>;
  return (
    <Facts
      missing="Not read"
      rows={[
        ["Medicine", read.medicine_name],
        ["Manufacturer", read.manufacturer ?? report.record?.manufacturer],
        ["Batch number", print(report.ocr_batch_number)],
        ["Manufacturing date", formatDay(report.ocr_manufacturing_date) || read.manufacturing_date],
        ["Expiry date", formatDay(report.ocr_expiry_date) || read.expiry_date],
        ["Verification ID", print(verificationCode(report.verification_id))],
      ]}
    />
  );
}

/** The report of the AI as it was on the day the request was sent. Nobody can change it. */
export default function AiReport({ report, photo, complete = false }) {
  const { label, tone } = RESULTS[report.verification_status];
  return (
    <>
      <div className="ai-verdict" data-tone={tone}>
        <h3>
          <ToneIcon tone={tone} />
          {label}
        </h3>
        <p>{report.explanation}</p>
        <p className="aside">
          Made by the software on {formatMoment(report.verification_date)}. It is not the opinion of a professional.
        </p>
      </div>
      <Findings check={report} />
      <Comparison fields={reportFields(report)} photo={photo} edited={report.fields_edited_by_user} />
      {complete ? (
        <>
          <MatchedRecord record={report.record} />
          <HowChecked check={report} />
        </>
      ) : (
        <details>
          <summary>How the software checked it</summary>
          <HowChecked check={report} />
        </details>
      )}
    </>
  );
}
