import { Link } from "react-router";

import Activity from "../../components/Activity.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getAdminStats, getAttention } from "../../services/api.js";
import { count } from "../../text.js";
import { KINDS } from "../admin/kinds.jsx";

const WORK = [
  ["unassigned_reviews", "expert review to assign", "expert reviews to assign", "/admin/reviews?group=pending"],
  ["open_reports", "flagged report to answer", "flagged reports to answer", "/admin/reports"],
  ["code_reviews", "scanned code to look at", "scanned codes to look at", "/admin/qr-scans"],
  [
    "new_professionals",
    "professional to approve",
    "professionals to approve",
    "/admin/users?role=HEALTHCARE_PROFESSIONAL&approval=PENDING",
  ],
];
const STATES = { expired: "expired", outdated: "not checked for a long time" };

/** What waits for an admin, then the state of the service. */
export default function AdminHome() {
  const stats = useRequest((signal) => getAdminStats(30, signal), []);
  const attention = useRequest(getAttention, []);
  const waiting = stats.data?.verifications.waiting;
  const total = waiting && WORK.reduce((sum, [key]) => sum + waiting[key], 0);
  return (
    <Page
      title="Dashboard"
      heading={
        total === undefined
          ? "Administration"
          : total === 0
            ? "Nothing is waiting for you"
            : `${count(total, "task is", "tasks are")} waiting for you`
      }
    >
      <Loaded request={stats}>
        {(data) => (
          <>
            <div className="facts-row">
              {WORK.map(([key, one, many, to]) => (
                <Link key={key} to={to} data-open={waiting[key] > 0 || undefined}>
                  <strong>{waiting[key].toLocaleString("en-GB")}</strong> {waiting[key] === 1 ? one : many}
                </Link>
              ))}
            </div>
            <section>
              <div className="section-head">
                <h2>{count(data.verifications.total, "verification")} in 30 days</h2>
                <Link to="/admin/analytics">Analytics</Link>
              </div>
              <ShareBar total={data.verifications.total} byStatus={data.verifications.by_status} />
            </section>
            <div className="columns">
              <Records data={data} attention={attention.data} />
              <Activity events={data.activity.slice(0, 6)} more={<Link to="/admin/activity">Audit log</Link>} />
            </div>
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Records({ data, attention }) {
  const old = Object.entries(attention ?? {}).filter(([, number]) => number > 0);
  return (
    <section>
      <div className="section-head">
        <h2>Records</h2>
        <Link to="/admin/imports">Import a file</Link>
      </div>
      <p>
        <Link to="/admin/medicines">{count(data.medicines, "medicine")}</Link> from{" "}
        <Link to="/admin/manufacturers">{count(data.manufacturers, "manufacturer")}</Link>, with{" "}
        {count(data.batches, "batch", "batches")} to compare packages with.
      </p>
      {attention && old.length === 0 && <p>No record is out of date.</p>}
      {old.length > 0 && (
        <>
          <h3>To check against the source again</h3>
          <ul className="tips">
            {old.map(([key, number]) => {
              const [path, state] = key.split(":");
              const [kind, { title }] = Object.entries(KINDS).find(([name, one]) => (one.path ?? name) === path);
              return (
                <li key={key}>
                  <Link to={`/admin/${kind}?state=${state}`}>
                    {title}: {number.toLocaleString("en-GB")} {STATES[state] ?? state}
                  </Link>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
