import { formatMoment, verificationCode } from "../utils/text.js";

const ACTIONS = {
  check: "made verification",
  report: "reported",
  review: "answered a report on",
  registration: "created an account",
};

/** The newest checks, reports and accounts. `more` links to the full log. */
export default function Activity({ events, more }) {
  return (
    <section>
      <div className="section-head">
        <h2>Latest activity</h2>
        {more}
      </div>
      <ul className="activity">
        {events.map((event, index) => (
          <li key={index}>
            <span>
              <strong>{event.by ?? "A visitor without an account"}</strong> {ACTIONS[event.kind]}
              {event.subject !== null && ` ${verificationCode(event.subject)}`}
            </span>
            <time dateTime={event.at}>{formatMoment(event.at)}</time>
          </li>
        ))}
      </ul>
    </section>
  );
}
