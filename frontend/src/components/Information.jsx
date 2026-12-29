import SourceNote from "./SourceNote.jsx";

const TOPICS = [
  ["uses", "Uses"],
  ["mechanism", "How it works"],
  ["side_effects", "Common side effects"],
  ["precautions", "Precautions"],
  ["contraindications", "Contraindications"],
  ["interactions", "Major medicine interactions"],
  ["storage", "Storage"],
];

/** What each source says about a medicine. Approved labels and general texts are kept apart. */
export default function Information({ items }) {
  if (items.length === 0) {
    return (
      <p>
        No medical information from a source is recorded for this medicine. Ask a doctor or pharmacist, or read the
        leaflet in the package.
      </p>
    );
  }
  return items.map((item) => {
    const approved = item.basis === "APPROVED_LABEL";
    return (
      <article key={item.information_id} className="information">
        <header>
          <h3>{item.about}</h3>
          <p className="aside">
            {approved
              ? `From an approved label${item.jurisdiction ? ` in the ${item.jurisdiction}` : ""}. Approved uses can differ in India.`
              : "General educational information. It is not a list of approved uses."}
          </p>
        </header>
        {item.classification && (
          <p>
            <strong>Prescription classification{item.jurisdiction ? ` (${item.jurisdiction})` : ""}:</strong>{" "}
            {item.classification}
          </p>
        )}
        <div>
          {TOPICS.map(([name, label]) => {
            const text = name === "interactions" ? item.interactions.join("\n\n") : item[name];
            if (!text) return null;
            return (
              <details key={name} open={name === "uses"}>
                <summary>{name === "uses" && approved ? "Approved uses" : label}</summary>
                <p className="written">{text}</p>
              </details>
            );
          })}
        </div>
        <SourceNote
          source={item.source}
          url={item.source_url}
          reference={item.source_reference}
          updated={item.source_updated}
          verified={item.last_verified}
        />
      </article>
    );
  });
}
