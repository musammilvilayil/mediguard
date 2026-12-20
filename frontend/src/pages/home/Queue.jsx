import { Link } from "react-router";

import PhotoThumb from "../../components/PhotoThumb.jsx";
import { checkName, count, describeConflicts, formatWait } from "../../text.js";

/** Suspicious checks as a work list: the package, what differs, and how long ago. */
export default function Queue({ data: { total, items }, more }) {
  if (total === 0) return <p className="empty">Nothing is waiting. New suspicious checks will appear here.</p>;
  return (
    <section className="queue">
      <ul>
        {items.map((item) => (
          <li key={item.verification_id}>
            <PhotoThumb id={item.verification_id} deleted={item.cleared} />
            <div>
              <h2>
                <Link to={`/checks/${item.verification_id}`}>
                  {checkName(item)}
                </Link>
              </h2>
              <p className="differs">{describeConflicts(item.conflicts) || "Differs from the record"}</p>
              <p className="aside">
                {item.ocr_batch_number ? (
                  <>
                    Batch <span className="print">{item.ocr_batch_number}</span>
                  </>
                ) : (
                  "Batch not read"
                )}
                , checked {formatWait(item.verification_date)}
              </p>
            </div>
          </li>
        ))}
      </ul>
      {total > items.length && (
        <p>
          <Link to={more}>See all {count(total, "check")}</Link>
        </p>
      )}
    </section>
  );
}
