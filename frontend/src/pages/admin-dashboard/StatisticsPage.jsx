import { useState } from "react";
import { Link } from "react-router";

import Activity from "../../components/Activity.jsx";
import Bars from "../../components/Bars.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import Trend from "../../components/Trend.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getAdminStats } from "../../services/api.js";
import { count, FIELDS, REVIEWS, ROLES } from "../../utils/text.js";

const RANGES = [7, 30, 90];

export default function StatisticsPage() {
  const [days, setDays] = useState(30);
  const request = useRequest((signal) => getAdminStats(days, signal), [days]);
  const results = request.data?.verifications;

  return (
    <Page
      title="Verification results"
      heading={results ? `${count(results.total, "verification")} in ${results.days} days` : "Verification results"}
      actions={
        <fieldset className="choice">
          <legend className="visually-hidden">Time range</legend>
          {RANGES.map((range) => (
            <label key={range}>
              <input type="radio" name="range" checked={days === range} onChange={() => setDays(range)} />
              {range} days
            </label>
          ))}
        </fieldset>
      }
    >
      <Loaded request={request}>
        {(data) => (
          <>
            <Results data={data.verifications} />
            <Service data={data} />
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Results({ data }) {
  return (
    <>
      <ShareBar total={data.total} byStatus={data.by_status} />
      {data.total > 0 && (
        <div className="chart-desk">
          <Trend stats={data} />
          <div>
            <section>
              <h2>What differs on suspicious packages</h2>
              <Bars items={Object.entries(data.conflicts).map(([key, value]) => ({ label: FIELDS[key], value }))} />
            </section>
            {data.top_suspicious.length > 0 && (
              <section>
                <h2>Names on suspicious packages</h2>
                <Bars items={data.top_suspicious.map((row) => ({ label: row.medicine_name, value: row.count }))} />
                <p className="aside">It may be the copied brand, not the cause.</p>
              </section>
            )}
            <section>
              <h2>Who made them</h2>
              <Bars items={Object.entries(ROLES).map(([key, label]) => ({ label, value: data.by_role[key] }))} />
              <p className="aside">Visitors without an account count as consumers.</p>
            </section>
          </div>
        </div>
      )}
    </>
  );
}

function Service({ data }) {
  return (
    <div className="columns">
      <div className="stack">
        <Counts title="Reports" names={REVIEWS} values={data.reports_by_status} />
        <Counts title="Accounts" names={ROLES} values={data.users_by_role} />
        <Counts
          title="Records"
          names={{ medicines: "Medicines", batches: "Batches", manufacturers: "Manufacturers" }}
          values={data}
        />
      </div>
      <Activity events={data.activity} more={<Link to="/admin/activity">Audit log</Link>} />
    </div>
  );
}

function Counts({ title, names, values }) {
  return (
    <section>
      <h2>{title}</h2>
      <dl className="counts">
        {Object.entries(names).map(([key, label]) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd>{values[key].toLocaleString("en-GB")}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
