import { Link } from "react-router";

import Activity from "../../components/Activity.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import PhotoThumb from "../../components/PhotoThumb.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getAdminStats, getReports } from "../../services/api.js";
import { count, formatWait, ROLES } from "../../text.js";

/** Reports waiting for an answer, then the state of the service. */
export default function AdminHome() {
  const reports = useRequest((signal) => getReports({ review_status: "PENDING", limit: 4 }, signal), []);
  const stats = useRequest((signal) => getAdminStats(30, signal), []);
  const waiting = reports.data?.total;
  return (
    <Page
      title="Start"
      heading={
        waiting === undefined
          ? "Reports"
          : waiting === 0
            ? "No report is waiting"
            : `${count(waiting, "report is", "reports are")} waiting for you`
      }
      actions={
        waiting > 0 && (
          <Link to="/admin/reports" className="button main-action big">
            Answer reports
          </Link>
        )
      }
    >
      <Loaded request={reports}>{({ items }) => items.length > 0 && <Waiting items={items} />}</Loaded>
      <Loaded request={stats}>
        {(data) => (
          <>
            <div className="facts-row">
              <Link to="/admin/medicines">
                <strong>{data.medicines}</strong> medicines with {count(data.batches, "batch", "batches")}
              </Link>
              <Link to="/admin/users">
                <strong>{Object.values(data.users_by_role).reduce((sum, number) => sum + number, 0)}</strong> accounts,{" "}
                {Object.keys(ROLES)
                  .filter((role) => role !== "CONSUMER")
                  .reduce((sum, role) => sum + data.users_by_role[role], 0)}{" "}
                of them staff
              </Link>
              <Link to="/admin/checks">
                <strong>{data.verifications.total}</strong> checks in 30 days
              </Link>
            </div>
            <div className="columns">
              <section>
                <div className="section-head">
                  <h2>Results in 30 days</h2>
                  <Link to="/statistics">Statistics</Link>
                </div>
                <ShareBar total={data.verifications.total} byStatus={data.verifications.by_status} />
              </section>
              <Activity events={data.activity.slice(0, 6)} more={<Link to="/admin/activity">Activity log</Link>} />
            </div>
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Waiting({ items }) {
  return (
    <ul className="waiting">
      {items.map((report) => (
        <li key={report.report_id}>
          <PhotoThumb id={report.verification_id} />
          <div>
            <p className="reason">{report.report_reason}</p>
            <p className="aside">
              <Link to={`/checks/${report.verification_id}`}>
                {report.ocr_medicine_name ?? `Check ${report.verification_id}`}
              </Link>
              , reported {formatWait(report.reported_at)} by a {ROLES[report.reporter_role].toLowerCase()}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}
