import { Link, useSearchParams } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getMyReviews } from "../../services/api.js";
import { count, EXPERT_REVIEWS, formatMoment, REVIEW_GROUPS, verificationCode } from "../../utils/text.js";

const PAGE = 20;

export default function MyReviewsPage() {
  const [params, setParams] = useSearchParams();
  const group = params.get("group") ?? "";
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const request = useRequest((signal) => getMyReviews({ group, limit: PAGE, offset }, signal), [group, offset]);
  const show = (next) => setParams(Object.entries({ group, ...next }).filter(([, value]) => value));
  return (
    <Page title="My Expert Reviews" intro="Packages that you sent to a healthcare professional, and the answers.">
      <fieldset className="choice">
        <legend className="visually-hidden">Which requests to show</legend>
        {Object.entries({ "": "All", ...REVIEW_GROUPS }).map(([value, label]) => (
          <label key={value}>
            <input type="radio" name="group" checked={group === value} onChange={() => show({ group: value })} />
            {label}
          </label>
        ))}
      </fieldset>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 && group ? (
            <p className="empty">None of your requests is in this list.</p>
          ) : total === 0 ? (
            <div className="empty">
              <p>
                You have not asked for a review yet. When a verification says “Suspicious”, its page has the button
                “Request Expert Review”.
              </p>
              <Link to="/check" className="button">
                Verify a medicine
              </Link>
            </div>
          ) : (
            <>
              <p role="status">{count(total, "request")}</p>
              <MyReviewsTable items={items} />
              <Pager total={total} limit={PAGE} offset={offset} onMove={(next) => show({ offset: next })} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

export function MyReviewsTable({ items }) {
  return (
    <table className="stacking reviews-table">
      <caption className="visually-hidden">My expert reviews</caption>
      <thead>
        <tr>
          <th scope="col">Review ID</th>
          <th scope="col">Medicine</th>
          <th scope="col">Status</th>
          <th scope="col">Sent</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.review_number}>
            <th scope="row">
              <Link to={`/my-reviews/${item.review_number}`}>{item.review_number}</Link>
            </th>
            <td data-label="Medicine">{item.medicine_name ?? verificationCode(item.verification_id)}</td>
            <td data-label="Status">{EXPERT_REVIEWS[item.status]}</td>
            <td data-label="Sent">{formatMoment(item.submitted_at)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
