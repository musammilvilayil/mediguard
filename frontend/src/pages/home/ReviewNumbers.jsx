import { Link } from "react-router";

/** The four numbers of a dashboard. Each one opens its list. */
export default function ReviewNumbers({ rows }) {
  return (
    <div className="facts-row">
      {rows.map(([value, label, to]) => (
        <Link key={label} to={to}>
          <strong>{value.toLocaleString("en-GB")}</strong> {label}
        </Link>
      ))}
    </div>
  );
}
