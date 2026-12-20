import { ToneIcon } from "./ResultMark.jsx";

/** Every issue and every piece of evidence, and how complete the evidence is. */
export default function Findings({ check }) {
  return (
    <section className="findings">
      {check.confidence !== null && (
        <div className="confidence">
          <h2 id="confidence">Evidence</h2>
          <p>
            <strong>{check.confidence}</strong> of 100
          </p>
          <span className="track" role="img" aria-labelledby="confidence">
            <span style={{ inlineSize: `${check.confidence}%` }} />
          </span>
          <p className="aside">{check.confidence_meaning}</p>
        </div>
      )}
      <List title="Issues" items={check.issues} tone="suspicious" empty="No issue was found." />
      <List title="What fits" items={check.evidence} tone="genuine" empty="Nothing could be confirmed." />
    </section>
  );
}

function List({ title, items, tone, empty }) {
  return (
    <div>
      <h3>
        {title} <span className="aside">{items.length}</span>
      </h3>
      {items.length === 0 ? (
        <p className="aside">{empty}</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item}>
              <ToneIcon tone={tone} />
              <span>{item}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
