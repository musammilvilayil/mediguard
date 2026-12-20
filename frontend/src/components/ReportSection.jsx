import { useState } from "react";

import { useSubmit } from "../hooks/useSubmit.js";
import { flagCheck } from "../services/api.js";
import { formatMoment, REVIEWS } from "../text.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

const OPEN = ["PENDING", "UNDER_REVIEW"];

/** Asking an admin to look at a check, and what became of it. Works without an account too. */
export default function ReportSection({ check, user, onSaved }) {
  const [writing, setWriting] = useState(false);
  const [reason, setReason] = useState("");
  const { submit, busy, error } = useSubmit(flagCheck);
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
      <h2>Request further review</h2>
      {check.reports.map((report) => (
        <article key={report.report_id} className="report">
          <p>{report.report_reason}</p>
          <p className="aside">
            Sent {formatMoment(report.reported_at)}. {REVIEWS[report.review_status]}.
          </p>
          {report.admin_remarks && <p className="written">Answer: {report.admin_remarks}</p>}
        </article>
      ))}
      {!writing && !(waiting && (user?.role ?? "CONSUMER") === "CONSUMER") && (
        <>
          <p>
            Not sure about this result, or does something look wrong? An admin will look at it. The result above
            stays as it is.
            {!user && " Come back to this tab to see the answer."}
          </p>
          <button type="button" className="quiet" onClick={() => setWriting(true)}>
            Request a review
          </button>
        </>
      )}
      {writing && (
        <form onSubmit={save}>
          <FormField
            label="What should be looked at?"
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
              {busy ? "Sending…" : "Send request"}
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
