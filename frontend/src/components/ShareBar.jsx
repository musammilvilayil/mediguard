import { RESULTS } from "../utils/text.js";
import { ToneIcon } from "./ResultMark.jsx";

/** How the checks split into the three results: one bar, with every number written out. */
export default function ShareBar({ total, byStatus }) {
  return (
    <div className="share">
      {total > 0 && (
        <div className="share-bar" aria-hidden="true">
          {Object.entries(RESULTS)
            .filter(([status]) => byStatus[status] > 0)
            .map(([status, { tone }]) => (
              <span key={status} data-tone={tone} style={{ flexGrow: byStatus[status] }} />
            ))}
        </div>
      )}
      <dl>
        {Object.entries(RESULTS).map(([status, { label, tone }]) => (
          <div key={status}>
            <dt>
              <ToneIcon tone={tone} />
              {label}
            </dt>
            <dd>
              {byStatus[status].toLocaleString("en-GB")}
              {total > 0 && <span>{Math.round((100 * byStatus[status]) / total)}%</span>}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
