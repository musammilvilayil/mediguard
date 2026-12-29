/** Names and values: [[name, value], …]. What is not known is said, unless `known` leaves it out. */
export default function Facts({ rows, known = false, missing = "Not recorded" }) {
  return (
    <dl className="facts sheet-facts">
      {rows
        .filter(([, value]) => !known || (value ?? "") !== "")
        .map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{(value ?? "") === "" ? <span className="aside">{missing}</span> : value}</dd>
          </div>
        ))}
    </dl>
  );
}
