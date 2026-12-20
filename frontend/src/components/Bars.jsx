/** A short ranking. Every bar has its name and number in words. */
export default function Bars({ items, unit }) {
  const longest = Math.max(1, ...items.map(({ value }) => value));
  return (
    <ol className="bars">
      {items.map(({ label, value }) => (
        <li key={label}>
          <span>{label}</span>
          <span className="number">{unit ? unit(value) : value.toLocaleString("en-GB")}</span>
          <span className="track">
            <span style={{ inlineSize: `${(100 * value) / longest}%` }} />
          </span>
        </li>
      ))}
    </ol>
  );
}
