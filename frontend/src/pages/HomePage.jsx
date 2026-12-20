import { Link } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import CheckForm from "../components/CheckForm.jsx";
import ChecksTable from "../components/ChecksTable.jsx";
import { Loaded } from "../components/Feedback.jsx";
import Page from "../components/Page.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { getAdminStats, getHistory, getMyReports, getReports, getStats } from "../services/api.js";
import { count, formatMoment, RESULTS, REVIEWS } from "../text.js";
import AboutPage from "./AboutPage.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";

/** Visitors see what MediGuard is. Signed-in people start at their own work. */
export default function HomePage() {
  const { user } = useAuth();
  if (!user) return <AboutPage />;
  return user.role === "ADMIN" ? <AdminHome /> : <PersonalHome staff={user.role !== "CONSUMER"} />;
}

function PersonalHome({ staff }) {
  return (
    <Page title="Start" heading="Check a package" wide>
      <div className="check-layout">
        <CheckForm />
        <div className="home-lists">
          {staff && <SuspiciousChecks />}
          {staff && <LastThirtyDays load={getStats} />}
          <LatestChecks />
          <MyReports />
        </div>
      </div>
    </Page>
  );
}

function AdminHome() {
  return (
    <Page title="Start" heading="Waiting for you" wide>
      <div className="home-lists">
        <WaitingReports />
        <LastThirtyDays load={async (days, signal) => (await getAdminStats(days, signal)).verifications} />
        <SuspiciousChecks />
      </div>
    </Page>
  );
}

function LatestChecks() {
  const request = useRequest((signal) => getHistory({ limit: 5 }, signal), []);
  return (
    <section>
      <h2>Your latest checks</h2>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p>
              Nothing yet. Your first result will appear here. To see how it works, use a{" "}
              <Link to="/check">sample photo</Link>.
            </p>
          ) : (
            <>
              <ChecksTable items={items} label="Your latest checks" />
              {total > items.length && (
                <p>
                  <Link to="/history">See all {total} checks</Link>
                </p>
              )}
            </>
          )
        }
      </Loaded>
    </section>
  );
}

function SuspiciousChecks() {
  const request = useRequest((signal) => getHistory({ scope: "suspicious", limit: 5 }, signal), []);
  return (
    <section>
      <h2>Latest suspicious checks</h2>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p>No check has come back as suspicious.</p>
          ) : (
            <>
              <ChecksTable items={items} label="Latest suspicious checks" />
              <p>
                <Link to="/suspicious">See all suspicious checks ({total})</Link>
              </p>
            </>
          )
        }
      </Loaded>
    </section>
  );
}

function MyReports() {
  const request = useRequest((signal) => getMyReports({ limit: 5 }, signal), []);
  if (request.data?.total === 0) return null;
  return (
    <section>
      <h2>Your reports</h2>
      <Loaded request={request}>
        {({ items }) => (
          <ul className="plain-list">
            {items.map((report) => (
              <li key={report.report_id}>
                <Link to={`/checks/${report.verification_id}`}>Check {report.verification_id}</Link>:{" "}
                {REVIEWS[report.review_status].toLowerCase()}
                {report.admin_remarks && <p>{report.admin_remarks}</p>}
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </section>
  );
}

function WaitingReports() {
  const request = useRequest((signal) => getReports({ review_status: "PENDING", limit: 5 }, signal), []);
  return (
    <section>
      <h2>Reports</h2>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p>No report is waiting for review.</p>
          ) : (
            <>
              <ul className="plain-list">
                {items.map((report) => (
                  <li key={report.report_id}>
                    <p>{report.report_reason}</p>
                    <p className="aside">
                      {report.ocr_medicine_name ?? "No name read"}, sent {formatMoment(report.reported_at)}
                    </p>
                  </li>
                ))}
              </ul>
              <Link to="/admin/reports" className="button">
                Review {count(total, "report")}
              </Link>
            </>
          )
        }
      </Loaded>
    </section>
  );
}

function LastThirtyDays({ load }) {
  const request = useRequest((signal) => load(30, signal), []);
  return (
    <section>
      <h2>Checks in the last 30 days</h2>
      <Loaded request={request}>
        {({ total, by_status }) => (
          <>
            <dl className="totals">
              {Object.entries(RESULTS).map(([status, { label, tone }]) => (
                <div key={status}>
                  <dt>
                    <ToneIcon tone={tone} />
                    {label}
                  </dt>
                  <dd>{by_status[status]}</dd>
                </div>
              ))}
            </dl>
            <p>
              {count(total, "check")} in all. <Link to="/statistics">See the statistics</Link>
            </p>
          </>
        )}
      </Loaded>
    </section>
  );
}
