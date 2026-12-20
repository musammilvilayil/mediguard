export default function Pager({ total, limit, offset, onMove }) {
  if (total <= limit) return null;
  const last = Math.min(offset + limit, total);
  return (
    <nav className="pager" aria-label="Pages">
      <button type="button" className="quiet" disabled={offset === 0} onClick={() => onMove(Math.max(0, offset - limit))}>
        Previous
      </button>
      <p>
        {offset + 1} to {last} of {total.toLocaleString("en-GB")}
      </p>
      <button type="button" className="quiet" disabled={last >= total} onClick={() => onMove(offset + limit)}>
        Next
      </button>
    </nav>
  );
}
