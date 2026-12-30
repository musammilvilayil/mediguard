import { useEffect, useState } from "react";

import { Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { getActivity } from "../../services/api.js";
import { count, formatMoment, REVIEWS, ROLES, verificationCode } from "../../utils/text.js";
import { KINDS } from "./kinds.jsx";

const PAGE = 30;
// What happened, in the words of a sentence that starts with a person's name.
const EVENTS = {
  signed_in: ["Signed in", () => "signed in"],
  sign_in_failed: [
    "Failed sign-in",
    ({ user_id: id }) => (id ? `Failed sign-in to account ${id}` : "Failed sign-in with an unknown email"),
  ],
  registered: ["Account created by its owner", () => "created an account"],
  professional_applied: ["Professional registered", () => "registered as a healthcare professional"],
  professional_approved: ["Professional approved", (e) => `approved account ${e.user_id} as a professional`],
  professional_rejected: ["Professional rejected", (e) => `did not approve account ${e.user_id}`],
  profile_changed: ["Name changed", () => "changed their name or phone number"],
  password_changed: ["Password changed", () => "changed their password"],
  user_created: ["Account added", (e) => `added account ${e.user_id} as ${role(e.role)}`],
  user_role_changed: [
    "Role changed",
    (e) => `changed the role of account ${e.user_id} from ${role(e.before)} to ${role(e.after)}`,
  ],
  user_changed: ["Account details changed", (e) => `changed the details of account ${e.user_id}`],
  user_enabled: ["Account switched on", (e) => `switched on account ${e.user_id}`],
  user_disabled: ["Account switched off", (e) => `switched off account ${e.user_id}`],
  manufacturer_added: ["Manufacturer added", (e) => `added manufacturer ${e.manufacturer_id}`],
  manufacturer_changed: ["Manufacturer changed", (e) => `changed manufacturer ${e.manufacturer_id}`],
  manufacturer_deleted: ["Manufacturer deleted", (e) => `deleted manufacturer ${e.manufacturer_id}`],
  medicine_added: ["Medicine added", (e) => `added medicine ${e.medicine_id}`],
  medicine_changed: ["Medicine changed", (e) => `changed medicine ${e.medicine_id}`],
  medicine_deleted: ["Medicine deleted", (e) => `deleted medicine ${e.medicine_id}`],
  batch_added: ["Batch added", (e) => `added batch ${e.batch_id} to medicine ${e.medicine_id}`],
  batch_changed: ["Batch changed", (e) => `changed batch ${e.batch_id} of medicine ${e.medicine_id}`],
  batch_deleted: ["Batch deleted", (e) => `deleted batch ${e.batch_id} of medicine ${e.medicine_id}`],
  record_added: ["Record added", (e) => `added record ${e.record_id} in “${kind(e.kind)}”`],
  record_changed: ["Record changed", (e) => `changed record ${e.record_id} in “${kind(e.kind)}”`],
  record_deleted: ["Record deleted", (e) => `deleted record ${e.record_id} in “${kind(e.kind)}”`],
  data_imported: [
    "File imported",
    (e) => `imported a file: ${e.added} added, ${e.updated} updated, ${e.rejected} left out`,
  ],
  review_requested: ["Expert review requested", (e) => `asked for expert review ${review(e.request_id)}`],
  review_assigned: [
    "Expert review assigned",
    (e) => `gave expert review ${review(e.request_id)} to account ${e.user_id}`,
  ],
  review_started: ["Expert review begun", (e) => `began expert review ${review(e.request_id)}`],
  review_answered: ["Expert review answered", (e) => `answered expert review ${review(e.request_id)}`],
  review_closed: ["Expert review closed", (e) => `closed expert review ${review(e.request_id)}`],
  code_reported: ["Scan reported", (e) => `reported a discrepancy on scan ${e.scan_id}`],
  code_reviewed: [
    "Scan reviewed",
    (e) => `set scan ${e.scan_id} to “${REVIEWS[e.review_status] ?? e.review_status}”`,
  ],
  medicines_searched: [
    "Medicine search",
    (e) =>
      `${e.section === "rare" ? "Search in the rare disease section" : "Medicine search"}, ${e.found ? "found something" : "nothing found"}`,
  ],
  report_reviewed: [
    "Report answered",
    (e) => `set report ${e.report_id} to “${REVIEWS[e.review_status] ?? e.review_status}”`,
  ],
  notes_changed: ["Notes written", (e) => `wrote notes on ${verificationCode(e.verification_id)}`],
  history_exported: [
    "List downloaded",
    (e) => `downloaded ${count(e.count, "verification")} as ${String(e.format).toUpperCase()}`,
  ],
  old_checks_cleared: [
    "Old photos deleted",
    (e) => `Photo and text of ${count(e.count, "old verification")} deleted on schedule`,
  ],
};
const kind = (name) => {
  const path = String(name).replaceAll("_", "-");
  return Object.values(KINDS).find((one) => one.path === path)?.title ?? KINDS[path]?.title ?? name;
};
const review = (id) => `MR-${1000 + id}`;
const role = (name) => (ROLES[name] ?? String(name)).toLowerCase();

/** Who signed in and who changed what. */
export default function ActivityPage() {
  const { query, field } = useSearch();
  const [type, setType] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [offset, setOffset] = useState(0);
  useEffect(() => setOffset(0), [query, type, from, to]);
  const request = useRequest(
    (signal) =>
      getActivity({ actor: query, event_type: type, date_from: from, date_to: to, limit: PAGE, offset }, signal),
    [query, type, from, to, offset],
  );
  return (
    <Page
      title="Audit log"
      intro="Sign-ins, changes and reviews. It holds numbers of accounts and records, and no text from packages or searches."
    >
      <div className="filters row" role="search">
        <FormField label="Name or email" type="search" maxLength={100} {...field} />
        <FormField label="What happened" as="select" value={type} onChange={(event) => setType(event.target.value)}>
          <option value="">Anything</option>
          {Object.entries(EVENTS).map(([value, [label]]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </FormField>
        <FormField label="From" type="date" value={from} onChange={(event) => setFrom(event.target.value)} />
        <FormField label="To" type="date" value={to} onChange={(event) => setTo(event.target.value)} />
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">Nothing fits these filters.</p>
          ) : (
            <>
              <p role="status">{count(total, "event")}, newest first</p>
              <ol className="activity log">
                {items.map((event) => {
                  const describe = EVENTS[event.event_type]?.[1] ?? (() => event.event_type);
                  return (
                    <li key={event.event_id}>
                      <span>
                        {event.actor_name && <strong>{event.actor_name} </strong>}
                        {describe(event.event_data ?? {})}
                      </span>
                      <time dateTime={event.created_at}>{formatMoment(event.created_at)}</time>
                    </li>
                  );
                })}
              </ol>
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}
