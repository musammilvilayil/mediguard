import { useState } from "react";

import { useSubmit } from "../hooks/useSubmit.js";
import { flagCheck } from "../services/api.js";
import { formatMoment, REVIEWS } from "../text.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

const OPEN = ["PENDING", "UNDER_REVIEW"];

/** Flagging a check, and what became of earlier reports on it. */
export default function ReportSection({ check, user, onSaved }) {
  const [writing, setWriting] = useState(false);
  const [reason, setReason] = useState("");
  const { submit, busy, error } = useSubmit(flagCheck);
  const note = !check.is_owner; // staff looking at someone else's suspicious check
  const waiting = check.reports.some((report) => OPEN.includes(report.review_status));

  async function save(event) {
    event.preventDefault();
    if (await submit(check.verification_id, reason)) {
      setWriting(false);
      setReason("");
      onSaved();
    }
  }

  return (
    <section className="report-section">
      <h2>{note ? "Review notes" : "Think something is wrong?"}</h2>
      {check.reports.map((report) => (
        <article key={report.report_id} className="report">
          <p>{report.report_reason}</p>
          <p className="aside">
            Sent {formatMoment(report.reported_at)}. {REVIEWS[report.review_status]}.
          </p>
          {report.admin_remarks && <p>Answer: {report.admin_remarks}</p>}
        </article>
      ))}
      {!writing && !(waiting && user.role === "CONSUMER") && (
        <>
          <p>
            {note
              ? "Add what you know about this package. An admin sees your note."
              : "Report this check, and an admin will look at it. The result above stays as it is."}
          </p>
          <button type="button" className="quiet" onClick={() => setWriting(true)}>
            {note ? "Add a note" : "Report this check"}
          </button>
        </>
      )}
      {writing && (
        <form onSubmit={save}>
          <FormField
            label={note ? "Your note" : "What looks wrong?"}
            as="textarea"
            rows={4}
            required
            minLength={5}
            maxLength={2000}
            autoFocus
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <ErrorNote error={error} />
          <div className="actions">
            <button type="submit" disabled={busy}>
              {busy ? "Sending…" : note ? "Send note" : "Send report"}
            </button>
            <button type="button" className="quiet" onClick={() => setWriting(false)}>
              Cancel
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
