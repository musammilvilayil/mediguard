import { useState } from "react";
import { Link, useSearchParams } from "react-router";

import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import PhotoThumb from "../../components/PhotoThumb.jsx";
import ResultMark from "../../components/ResultMark.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { getReports, reviewReport } from "../../services/api.js";
import { count, formatMoment, REVIEWS, ROLES } from "../../utils/text.js";

const PAGE = 20;

export default function ReportsPage() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "PENDING";
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState(null);
  const request = useRequest(
    (signal) => getReports({ review_status: status === "ALL" ? "" : status, limit: PAGE, offset }, signal),
    [status, offset],
  );

  return (
    <Page
      title="Flagged reports"
      intro="Problems that people reported about a result. Open it, decide, and write what you found. They see your answer."
    >
      <fieldset className="choice">
        <legend className="visually-hidden">Which reports to show</legend>
        {Object.entries({ ...REVIEWS, ALL: "All reports" }).map(([value, label]) => (
          <label key={value}>
            <input
              type="radio"
              name="status"
              checked={status === value}
              onChange={() => {
                setOffset(0);
                setSaved(null);
                setParams({ status: value });
              }}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <p role="status" className={saved ? "note" : "visually-hidden"}>
        {saved}
      </p>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">There are no reports in this list.</p>
          ) : (
            <>
              <p>{count(total, "report")}, longest wait first</p>
              <div className="report-cards">
                {items.map((report) => (
                  <Report
                    key={`${report.report_id}-${report.reviewed_at}`}
                    report={report}
                    onSaved={(next) => {
                      setSaved(`Report ${next.report_id} is now “${REVIEWS[next.review_status]}”.`);
                      request.reload();
                    }}
                  />
                ))}
              </div>
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

function Report({ report, onSaved }) {
  const [status, setStatus] = useState(report.review_status === "PENDING" ? "UNDER_REVIEW" : report.review_status);
  const [remarks, setRemarks] = useState(report.admin_remarks ?? "");
  const { submit, busy, error } = useSubmit(reviewReport);

  return (
    <article className="report-card">
      <PhotoThumb id={report.verification_id} />
      <div>
      <header>
        <h2>
          <Link to={`/checks/${report.verification_id}`}>
            {report.ocr_medicine_name ?? "No name"}
            {report.ocr_batch_number && `, batch ${report.ocr_batch_number}`}
          </Link>
        </h2>
        <ResultMark status={report.verification_status} />
      </header>
      <blockquote>{report.report_reason}</blockquote>
      <p className="aside">
        Report {report.report_id} from{" "}
        {report.reporter_name
          ? `${report.reporter_name} (${ROLES[report.reporter_role].toLowerCase()})`
          : "a visitor without an account"}
        ,{" "}
        {formatMoment(report.reported_at)}.
        {report.reviewed_at &&
          ` ${REVIEWS[report.review_status]} by ${report.reviewer_name}, ${formatMoment(report.reviewed_at)}.`}
      </p>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const next = await submit(report.report_id, { review_status: status, admin_remarks: remarks });
          if (next) onSaved(next);
        }}
      >
        <FormField label="Decision" as="select" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="UNDER_REVIEW">Under review</option>
          <option value="RESOLVED">Resolved</option>
          <option value="DISMISSED">Dismissed</option>
        </FormField>
        <FormField
          label="Answer to the reporter"
          as="textarea"
          rows={2}
          maxLength={2000}
          value={remarks}
          onChange={(event) => setRemarks(event.target.value)}
        />
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save decision"}
        </button>
        <ErrorNote error={error} />
      </form>
      </div>
    </article>
  );
}
