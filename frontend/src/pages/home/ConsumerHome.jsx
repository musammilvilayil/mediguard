import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import PhotoThumb from "../../components/PhotoThumb.jsx";
import ResultMark from "../../components/ResultMark.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getHistory, getMyReports } from "../../services/api.js";
import { count, describeConflicts, formatMoment, RESULTS, REVIEWS } from "../../text.js";
import QuickCheck from "./QuickCheck.jsx";

/** One thing to do, then what became of the earlier checks. */
export default function ConsumerHome() {
  return (
    <div className="page">
      <title>Start · MediGuard</title>
      <QuickCheck heading="h1" />
      <LatestChecks />
      <MyReports />
    </div>
  );
}

function LatestChecks() {
  const request = useRequest((signal) => getHistory({ limit: 6 }, signal), []);
  return (
    <section>
      <div className="section-head">
        <h2>Your latest checks</h2>
        {request.data?.total > 6 && <Link to="/history">See all {count(request.data.total, "check")}</Link>}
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
                  <PhotoThumb id={item.verification_id} />
                  <div>
                    <ResultMark status={item.verification_status} />
                    <h3>
                      <Link to={`/checks/${item.verification_id}`}>
                        {item.ocr_medicine_name ?? `Check ${item.verification_id}, no name read`}
                      </Link>
                    </h3>
                    <p className="aside">
                      {[describeConflicts(item.conflicts), formatMoment(item.verification_date)]
                        .filter(Boolean)
                        .join(". ")}
                    </p>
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
      <h2>Your reports</h2>
      <ul className="answers">
        {request.data.items.map((report) => (
          <li key={report.report_id}>
            <p>
              <Link to={`/checks/${report.verification_id}`}>Check {report.verification_id}</Link>:{" "}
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
