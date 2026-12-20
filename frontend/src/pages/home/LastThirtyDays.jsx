import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import ShareBar from "../../components/ShareBar.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { count } from "../../text.js";

/** How much of it was your own work. */
export function OwnChecks({ mine }) {
  const own = Object.values(mine).reduce((sum, number) => sum + number, 0);
  return (
    <p className="aside">
      {own === 0 ? "None of them are yours." : `You made ${own === 1 ? "one" : own} of them.`}{" "}
      <Link to="/history">My checks</Link>
    </p>
  );
}

export default function LastThirtyDays({ load }) {
  const request = useRequest((signal) => load(30, signal), []);
  return (
    <section className="panel">
      <div className="section-head">
        <h2>{request.data ? `${count(request.data.total, "check")} in 30 days` : "Last 30 days"}</h2>
        <Link to="/statistics">Statistics</Link>
      </div>
      <Loaded request={request}>
        {({ total, by_status, mine }) => (
          <>
            <ShareBar total={total} byStatus={by_status} />
            <OwnChecks mine={mine} />
          </>
        )}
      </Loaded>
    </section>
  );
}
