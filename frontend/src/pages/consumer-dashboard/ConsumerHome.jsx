import { Link, useNavigate } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import PhotoThumb from "../../components/PhotoThumb.jsx";
import ResultMark from "../../components/ResultMark.jsx";
import SearchBox from "../../components/SearchBox.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getHistory, getMyReports, getMyReviews, getReviewCounts } from "../../services/api.js";
import {
  APPROVALS,
  checkName,
  count,
  formatMoment,
  RESULTS,
  REVIEWS,
  verificationCode,
} from "../../utils/text.js";
import { MyReviewsTable } from "./MyReviewsPage.jsx";
import LatestMessages from "../home/LatestMessages.jsx";
import QuickCheck from "../home/QuickCheck.jsx";
import ReviewNumbers from "../../components/ReviewNumbers.jsx";

/** The two ways to start, then what became of the requests and the earlier verifications. */
export default function ConsumerHome() {
  const { user } = useAuth();
  const navigate = useNavigate();
  return (
    <div className="page">
      <title>Dashboard · MediGuard</title>
      <div className="two-ways">
        <QuickCheck />
        <section>
          <h2>Look up a medicine</h2>
          <SearchBox
            label="Medicine, brand or active ingredient"
            value=""
            onSearch={(words) => navigate(words ? `/medicines?q=${encodeURIComponent(words)}` : "/medicines")}
          />
        </section>
      </div>
      {user.role === "HEALTHCARE_PROFESSIONAL" && (
        <p className="note">
          <strong>{APPROVALS[user.approval_status]}.</strong>{" "}
          {user.approval_status === "PENDING"
            ? "An admin checks your registration. Until then you can use everything that is open to the public."
            : "You can use everything that is open to the public. Ask an admin if you think this is a mistake."}
        </p>
      )}
      <Reviews />
      <LatestMessages title="Recent notifications" empty="Messages about your expert reviews appear here." />
      <LatestChecks />
      <MyReports />
    </div>
  );
}

function Reviews() {
  const counts = useRequest(getReviewCounts, []);
  const latest = useRequest((signal) => getMyReviews({ limit: 3 }, signal), []);
  return (
    <section>
      <div className="section-head">
        <h2>My Expert Reviews</h2>
        {latest.data?.total > 3 && <Link to="/my-reviews">See all {count(latest.data.total, "request")}</Link>}
      </div>
      <Loaded request={counts}>
        {(data) =>
          data.total === 0 ? (
            <p>
              Nothing yet. When a verification says “Suspicious”, you can send the package to a healthcare
              professional.
            </p>
          ) : (
            <ReviewNumbers
              rows={[
                [data.total, "requests in total", "/my-reviews"],
                [data.pending, "pending", "/my-reviews?group=pending"],
                [data.in_progress, "in progress", "/my-reviews?group=in_progress"],
                [data.completed, "completed", "/my-reviews?group=completed"],
              ]}
            />
          )
        }
      </Loaded>
      {latest.data?.total > 0 && <MyReviewsTable items={latest.data.items} />}
    </section>
  );
}

function LatestChecks() {
  const request = useRequest((signal) => getHistory({ limit: 6 }, signal), []);
  return (
    <section>
      <div className="section-head">
        <h2>Your latest verifications</h2>
        {request.data?.total > 6 && <Link to="/history">See all {count(request.data.total, "verification")}</Link>}
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p>
              Nothing yet. Your first result will appear here. To see how it works, use a{" "}
              <Link to="/check">sample photo</Link>.
            </p>
          ) : (
            <ul className="photo-cards">
              {items.map((item) => (
                <li key={item.verification_id} data-tone={RESULTS[item.verification_status].tone}>
                  <PhotoThumb id={item.verification_id} deleted={item.cleared} />
                  <div>
                    <ResultMark status={item.verification_status} />
                    <h3>
                      <Link to={`/checks/${item.verification_id}`}>{checkName(item)}</Link>
                    </h3>
                    <p>{item.finding}.</p>
                    <p className="aside">{formatMoment(item.verification_date)}</p>
                  </div>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </section>
  );
}

function MyReports() {
  const request = useRequest((signal) => getMyReports({ limit: 5 }, signal), []);
  if (!request.data?.total) return null;
  return (
    <section>
      <h2>Problems you reported</h2>
      <ul className="answers">
        {request.data.items.map((report) => (
          <li key={report.report_id}>
            <p>
              <Link to={`/checks/${report.verification_id}`}>{verificationCode(report.verification_id)}</Link>:{" "}
              {report.report_reason}
            </p>
            <p>
              <strong>{REVIEWS[report.review_status]}</strong>
              {report.admin_remarks && `. ${report.admin_remarks}`}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
