import { formatMoment, OBSERVATIONS } from "../utils/text.js";

/** The professional's own words, apart from the report of the software. */
export default function ReviewAnswer({ response }) {
  return (
    <article className="review-answer">
      <header>
        <p>
          <strong>{response.professional_name}</strong>
          {response.professional_designation && `, ${response.professional_designation}`}
        </p>
        <p className="aside">
          {response.sent_at ? `Completed on ${formatMoment(response.sent_at)}` : "Draft, not sent yet"}
        </p>
      </header>
      <dl>
        {Object.entries(OBSERVATIONS)
          .filter(([name]) => response[name])
          .map(([name, label]) => (
            <div key={name}>
              <dt>{label}</dt>
              <dd className="written">{response[name]}</dd>
            </div>
          ))}
      </dl>
    </article>
  );
}
