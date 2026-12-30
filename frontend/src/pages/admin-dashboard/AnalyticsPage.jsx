import { useState } from "react";
import { Link } from "react-router";

import Bars from "../../components/Bars.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import Trend from "../../components/Trend.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getAnalytics } from "../../services/api.js";
import { EXPERT_REVIEWS, formatMoment, SCANS } from "../../utils/text.js";
import { formatHours } from "./ProfessionalsPage.jsx";

const RANGES = [7, 30, 90];
const MEASURES = {
  verifications: "Verifications",
  qr_scans: "QR scans",
  medicine_searches: "Medicine searches",
  price_comparisons: "Price comparisons",
  expert_reviews: "Expert review requests",
};

/** What people use, and what was done with the records. Counts only. */
export default function AnalyticsPage() {
  const [days, setDays] = useState(30);
  const [measure, setMeasure] = useState("verifications");
  const request = useRequest((signal) => getAnalytics(days, signal), [days]);
  return (
    <Page
      title="Analytics"
      intro="How much each part of MediGuard is used. Searches are counted without the words."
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
            <fieldset className="measures">
              <legend className="visually-hidden">What the chart shows</legend>
              {Object.entries(MEASURES).map(([key, name]) => (
                <label key={key}>
                  <input type="radio" name="measure" checked={measure === key} onChange={() => setMeasure(key)} />
                  <strong>{data.totals[key].toLocaleString("en-GB")}</strong>
                  {name}
                </label>
              ))}
            </fieldset>
            <Trend stats={data} measure={{ key: measure, name: MEASURES[measure] }} />
            <section>
              <div className="section-head">
                <h2>Results of verifications</h2>
                <Link to="/admin/results">What differs on suspicious packages</Link>
              </div>
              <ShareBar total={data.totals.verifications} byStatus={data.verification_results} />
            </section>
            <div className="columns three">
              <section>
                <h2>Results of QR scans</h2>
                <Bars
                  items={Object.entries(SCANS).map(([key, { label }]) => ({ label, value: data.scan_results[key] ?? 0 }))}
                />
              </section>
              <section>
                <h2>Expert reviews</h2>
                <Bars
                  items={Object.entries(EXPERT_REVIEWS).map(([key, label]) => ({
                    label,
                    value: data.reviews_by_status[key] ?? 0,
                  }))}
                />
                <p className="aside">Usual time to answer: {formatHours(data.median_answer_hours).toLowerCase()}.</p>
              </section>
              <section>
                <h2>Medicine searches</h2>
                <Bars
                  items={[
                    { label: "General search", value: data.searches.general },
                    { label: "Rare disease section", value: data.searches.rare },
                    { label: "Found nothing", value: data.searches.without_result },
                  ]}
                />
              </section>
              <section>
                <h2>Accounts</h2>
                <Counts
                  rows={[
                    ["People who signed in", data.users.signed_in],
                    ["Sign-ins", data.users.sign_ins],
                    ["Failed sign-ins", data.users.failed_sign_ins],
                    ["New accounts", data.users.registered],
                  ]}
                />
              </section>
              <section>
                <h2>Changes to the records</h2>
                <Counts
                  rows={[
                    ["Added", data.database_updates.added],
                    ["Changed", data.database_updates.changed],
                    ["Deleted", data.database_updates.deleted],
                    ["Files imported", data.database_updates.imported],
                  ]}
                />
                {data.last_import && <p className="aside">Last import on {formatMoment(data.last_import)}.</p>}
              </section>
            </div>
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Counts({ rows }) {
  return (
    <dl className="counts">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value.toLocaleString("en-GB")}</dd>
        </div>
      ))}
    </dl>
  );
}
