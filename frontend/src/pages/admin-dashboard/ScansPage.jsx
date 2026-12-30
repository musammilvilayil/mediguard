import { useState } from "react";
import { useSearchParams } from "react-router";

import Facts from "../../components/Facts.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { Mark } from "../../components/ResultMark.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { getScans, reviewScan } from "../../services/api.js";
import { count, formatDay, formatMoment, SCAN_REVIEWS, SCANS } from "../../utils/text.js";

const PAGE = 20;

/** Every scan, and the unregistered codes and discrepancies that somebody has to look at. */
export default function ScansPage() {
  const [params, setParams] = useSearchParams({ review: "PENDING" });
  const review = params.get("review") ?? "";
  const status = params.get("status") ?? "";
  const reported = params.get("reported") ?? "";
  const { query, field } = useSearch();
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState("");
  const request = useRequest(
    (signal) =>
      getScans({ review_status: review, scan_status: status, reported, q: query, limit: PAGE, offset }, signal),
    [review, status, reported, query, offset],
  );
  function change(name, value) {
    setOffset(0);
    setSaved("");
    setParams({ review, status, reported, [name]: value });
  }
  return (
    <Page
      title="Scans and discrepancies"
      intro="Codes that are not registered, that differ from their record, or that a professional reported."
    >
      <div className="filters row" role="search">
        <FormField label="Medicine, batch or product number" type="search" maxLength={100} {...field} />
        <FormField label="Review" as="select" value={review} onChange={(event) => change("review", event.target.value)}>
          <option value="">All scans</option>
          <Options of={SCAN_REVIEWS} />
        </FormField>
        <FormField label="Result" as="select" value={status} onChange={(event) => change("status", event.target.value)}>
          <option value="">Any result</option>
          <Options of={Object.fromEntries(Object.entries(SCANS).map(([key, { label }]) => [key, label]))} />
        </FormField>
        <FormField
          label="Report"
          as="select"
          value={reported}
          onChange={(event) => change("reported", event.target.value)}
        >
          <option value="">With or without</option>
          <option value="true">Reported by a professional</option>
        </FormField>
      </div>
      <p role="status" className={saved ? "note" : "visually-hidden"}>
        {saved}
      </p>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">
              {review === "PENDING" ? "No code is waiting for a review." : "No scans fit these filters."}
            </p>
          ) : (
            <>
              <p>{count(total, "scan")}, newest first</p>
              <div className="report-cards">
                {items.map((scan) => (
                  <Scan
                    key={`${scan.scan_id}-${scan.reviewed_at}`}
                    scan={scan}
                    onSaved={() => {
                      setSaved("The review was saved.");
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

const Options = ({ of }) =>
  Object.entries(of).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));

function Scan({ scan, onSaved }) {
  const waiting = scan.review_status !== "NOT_NEEDED";
  const [status, setStatus] = useState(
    ["PENDING", "NOT_NEEDED"].includes(scan.review_status) ? "UNDER_REVIEW" : scan.review_status,
  );
  const [remarks, setRemarks] = useState(scan.admin_remarks ?? "");
  const { submit, busy, error } = useSubmit(reviewScan);
  return (
    <article className="report-card scan-card">
      <div>
        <header>
          <h2>{scan.medicine_name ?? "Medicine not known"}</h2>
          <Mark {...SCANS[scan.scan_status]} />
        </header>
        <ul className="tips">
          {scan.reasons.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
        <Facts
          known
          rows={[
            ["Product number", scan.gtin && <span className="print">{scan.gtin}</span>],
            ["Batch number", scan.batch_number && <span className="print">{scan.batch_number}</span>],
            ["Serial number", scan.serial_number && <span className="print">{scan.serial_number}</span>],
            ["Expiry date", formatDay(scan.expiry_date)],
          ]}
        />
        {scan.content ? (
          <p className="print decoded">{scan.content}</p>
        ) : (
          <p className="aside">The code was not about a medicine, so its text was not kept.</p>
        )}
        <p className="aside">
          Scan {scan.scan_id}, {formatMoment(scan.scanned_at)}. {SCAN_REVIEWS[scan.review_status]}
          {scan.reviewed_at && `, ${formatMoment(scan.reviewed_at)}`}.
        </p>
      </div>
      <div>
        {scan.discrepancy_note && (
          <figure>
            <blockquote>{scan.discrepancy_note}</blockquote>
            <figcaption className="aside">Reported by {scan.reported_by}</figcaption>
          </figure>
        )}
        {waiting ? (
          <form
            onSubmit={async (event) => {
              event.preventDefault();
              if (await submit(scan.scan_id, { review_status: status, admin_remarks: remarks.trim() || null })) onSaved();
            }}
          >
            <FormField label="Decision" as="select" value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="UNDER_REVIEW">Under review</option>
              <option value="RESOLVED">Resolved</option>
              <option value="DISMISSED">Dismissed</option>
            </FormField>
            <FormField
              label="What you found"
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
        ) : (
          <p>This code fits its record.</p>
        )}
      </div>
    </article>
  );
}
