import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import PhotoThumb from "../../components/PhotoThumb.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getAssignedReviews, getReviewCounts } from "../../services/api.js";
import { count, EXPERT_REVIEWS, formatWait, verificationCode } from "../../utils/text.js";
import LatestMessages from "../home/LatestMessages.jsx";
import ReviewNumbers from "../../components/ReviewNumbers.jsx";

/** The packages that wait for an answer, longest wait first. */
export default function ProfessionalHome() {
  const counts = useRequest(getReviewCounts, []);
  const open = useRequest((signal) => getAssignedReviews({ group: "in_progress", limit: 6 }, signal), []);
  const waiting = open.data?.total;
  return (
    <Page
      title="Dashboard"
      heading={
        waiting === undefined
          ? "Review requests"
          : waiting === 0
            ? "No package is waiting for you"
            : `${count(waiting, "package is", "packages are")} waiting for you`
      }
    >
      <Loaded request={open}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">You get a message here when somebody sends you a package.</p>
          ) : (
            <section className="queue">
              <ul>
                {items.map((item) => (
                  <li key={item.review_number}>
                    <PhotoThumb id={item.verification_id} />
                    <div>
                      <h2>
                        <Link to={`/reviews/${item.review_number}`}>
                          {item.medicine_name ?? verificationCode(item.verification_id)}
                        </Link>
                      </h2>
                      <p>{EXPERT_REVIEWS[item.status]}</p>
                      <p className="aside">
                        {item.review_number}, sent {formatWait(item.submitted_at)} by {item.consumer_name}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
              {total > items.length && (
                <p>
                  <Link to="/reviews">See all {count(total, "open request")}</Link>
                </p>
              )}
            </section>
          )
        }
      </Loaded>
      <Loaded request={counts}>
        {(data) => (
          <ReviewNumbers
            rows={[
              [data.total, "requests in total", "/reviews"],
              [data.pending, "pending", "/reviews?status=ASSIGNED"],
              [data.in_progress, "in progress", "/reviews?status=IN_REVIEW"],
              [data.completed, "completed", "/reviews?group=completed"],
            ]}
          />
        )}
      </Loaded>
      <LatestMessages title="Recent activity" empty="Nothing has happened yet." />
    </Page>
  );
}
