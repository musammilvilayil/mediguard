import { useEffect } from "react";
import { Link, useSearchParams } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import ResultMark from "../../components/ResultMark.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { getAllReviews, getAssignedReviews } from "../../services/api.js";
import { count, EXPERT_REVIEWS, formatMoment, REVIEW_GROUPS, verificationCode } from "../../utils/text.js";

const PAGE = 20;
const ALL = ["", ""];
// [name, group, status]. For a clinician, pending is received but not yet begun.
const LISTS = {
  ADMIN: [["All", ...ALL], ...Object.entries(REVIEW_GROUPS).map(([group, label]) => [label, group, ""])],
  HEALTHCARE_PROFESSIONAL: [
    ["All", ...ALL],
    ["Pending", "", "ASSIGNED"],
    ["In progress", "", "IN_REVIEW"],
    ["Review History", "completed", ""],
  ],
};

/** For a clinician their own requests, for an admin all of them. */
export default function CasesPage() {
  const { role } = useAuth();
  const admin = role === "ADMIN";
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const group = params.get("group") ?? "";
  const professional = params.get("professional") ?? "";
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const { query, field } = useSearch(params.get("q") ?? "");
  const load = admin ? getAllReviews : getAssignedReviews;
  const request = useRequest(
    (signal) => load({ status, group, q: query, professional_id: professional, limit: PAGE, offset }, signal),
    [status, group, query, professional, offset],
  );
  const change = (next, options) =>
    setParams(
      Object.entries({ q: query, professional, group, status, ...next }).filter(([, value]) => value),
      options,
    );
  useEffect(() => {
    if (query !== (params.get("q") ?? "")) change({ q: query }, { replace: true });
  }, [query]);
  const history = !admin && group === "completed";

  return (
    <Page
      title={history ? "Review History" : "Expert Review Requests"}
      intro={
        admin
          ? "Suspicious packages that people sent in. Each request goes straight to the clinician with the fewest open ones."
          : history
            ? "Packages that you have answered."
            : "Suspicious packages that people sent to you."
      }
    >
      <fieldset className="choice">
        <legend className="visually-hidden">Which requests to show</legend>
        {LISTS[role].map(([label, inGroup, inStatus]) => (
          <label key={label}>
            <input
              type="radio"
              name="group"
              checked={group === inGroup && (admin || status === inStatus)}
              onChange={() => change({ group: inGroup, status: inStatus })}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <div className="filters row" role="search">
        <FormField label="Review ID, medicine or name" type="search" maxLength={100} {...field} />
        {admin && (
          <FormField
            label="Status"
            as="select"
            value={status}
            onChange={(event) => change({ status: event.target.value })}
          >
            <option value="">Any status</option>
            {Object.entries(EXPERT_REVIEWS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </FormField>
        )}
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">
              {query || status || group || professional ? "No request fits these filters." : "There are no requests yet."}
            </p>
          ) : (
            <>
              <p role="status">{count(total, "request")}</p>
              <CasesTable items={items} admin={admin} />
              <Pager
                total={total}
                limit={PAGE}
                offset={offset}
                onMove={(next) => change({ offset: next })}
              />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

export function CasesTable({ items, admin = false }) {
  const base = admin ? "/admin/reviews" : "/reviews";
  return (
    <table className="stacking reviews-table">
      <caption className="visually-hidden">Expert review requests</caption>
      <thead>
        <tr>
          <th scope="col">Review ID</th>
          <th scope="col">Medicine</th>
          <th scope="col">Sent by</th>
          <th scope="col">AI result</th>
          <th scope="col">Sent</th>
          <th scope="col">Status</th>
          {admin && <th scope="col">Clinician</th>}
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.review_number}>
            <th scope="row">
              <Link to={`${base}/${item.review_number}`}>{item.review_number}</Link>
            </th>
            <td data-label="Medicine">{item.medicine_name ?? verificationCode(item.verification_id)}</td>
            <td data-label="Sent by">{item.consumer_name}</td>
            <td data-label="AI result">
              <ResultMark status={item.ai_status} />
            </td>
            <td data-label="Sent">{formatMoment(item.submitted_at)}</td>
            <td data-label="Status">{EXPERT_REVIEWS[item.status]}</td>
            {admin && <td data-label="Clinician">{item.professional_name ?? "None yet"}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
