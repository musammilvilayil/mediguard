export function Ingredients({ items }) {
  if (items.length === 0) return <span className="aside">Not recorded</span>;
  return items.map(({ name, strength }) => [name, strength].filter(Boolean).join(" ")).join(" + ");
}
