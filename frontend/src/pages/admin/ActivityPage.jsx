import { useEffect, useState } from "react";

import { Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { getActivity } from "../../services/api.js";
import { count, formatMoment, REVIEWS, ROLES } from "../../text.js";

const PAGE = 30;
// What happened, in the words of a sentence that starts with a person's name.
const EVENTS = {
  signed_in: ["Signed in", () => "signed in"],
  sign_in_failed: [
    "Failed sign-in",
    ({ user_id: id }) => (id ? `Failed sign-in to account ${id}` : "Failed sign-in with an unknown email"),
  ],
  registered: ["Account created by its owner", () => "created an account"],
  profile_changed: ["Name changed", () => "changed their name or phone number"],
  password_changed: ["Password changed", () => "changed their password"],
  user_created: ["Staff account added", (e) => `added account ${e.user_id} as ${role(e.role)}`],
  user_role_changed: [
    "Role changed",
    (e) => `changed the role of account ${e.user_id} from ${role(e.before)} to ${role(e.after)}`,
  ],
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
  report_reviewed: [
    "Review answered",
    (e) => `set report ${e.report_id} to “${REVIEWS[e.review_status] ?? e.review_status}”`,
  ],
  notes_changed: ["Notes written", (e) => `wrote notes on check ${e.verification_id}`],
  history_exported: [
    "List downloaded",
    (e) => `downloaded ${count(e.count, "check")} as ${String(e.format).toUpperCase()}`,
  ],
  old_checks_cleared: [
    "Old photos deleted",
    (e) => `Photo and text of ${count(e.count, "old check")} deleted on schedule`,
  ],
};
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
      title="Activity log"
      intro="Sign-ins and changes by staff. It holds numbers of accounts and records, and no text from packages."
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
