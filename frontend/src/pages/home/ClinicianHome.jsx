import { Link } from "react-router";

import Bars from "../../components/Bars.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import Trend from "../../components/Trend.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { downloadHistory, getHistory, getStats } from "../../services/api.js";
import { count, FIELDS } from "../../text.js";
import Queue from "./Queue.jsx";

/** The pattern first: how results move, what differs, on which names. Then the single cases. */
export default function ClinicianHome() {
  const stats = useRequest((signal) => getStats(30, signal), []);
  const latest = useRequest((signal) => getHistory({ scope: "suspicious", limit: 4 }, signal), []);
  const { submit: download, busy, error } = useSubmit(downloadHistory);
  return (
    <Page
      title="Start"
      heading={stats.data ? `${count(stats.data.by_status.SUSPICIOUS, "suspicious check")} in 30 days` : "Last 30 days"}
      actions={["pdf", "csv"].map((format) => (
        <button
          key={format}
          type="button"
          className="quiet"
          disabled={busy}
          onClick={() => download({ scope: "suspicious" }, format)}
        >
          Suspicious checks as {format.toUpperCase()}
        </button>
      ))}
    >
      <ErrorNote error={error} />
      <Loaded request={stats}>
        {(data) => (
          <>
            <ShareBar total={data.total} byStatus={data.by_status} />
            <p>
              {count(data.waiting.without_notes, "suspicious check has", "suspicious checks have")} no professional
              notes yet. <Link to="/suspicious?has_notes=false">Show them</Link>
            </p>
            <div className="chart-desk">
              <Trend stats={data} />
              <div>
                <section>
                  <h2>What differs from the record</h2>
                  <Bars items={Object.entries(data.conflicts).map(([key, value]) => ({ label: FIELDS[key], value }))} />
                </section>
                {data.top_suspicious.length > 0 && (
                  <section>
                    <h2>Names on suspicious packages</h2>
                    <Bars
                      items={data.top_suspicious.map((row) => ({ label: row.medicine_name, value: row.count }))}
                    />
                  </section>
                )}
              </div>
            </div>
          </>
        )}
      </Loaded>
      <section>
        <h2>Latest suspicious checks</h2>
        <Loaded request={latest}>{(data) => <Queue data={data} more="/suspicious" />}</Loaded>
      </section>
    </Page>
  );
}
