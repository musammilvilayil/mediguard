import { formatMoment } from "../text.js";

const ACTIONS = {
  check: "made check",
  report: "reported check",
  review: "answered a report on check",
  registration: "created an account",
};

export default function Activity({ events }) {
  return (
    <section>
      <h2>Latest activity</h2>
      <ul className="activity">
        {events.map((event, index) => (
          <li key={index}>
            <span>
              <strong>{event.by}</strong> {ACTIONS[event.kind]}
              {event.subject !== null && ` ${event.subject}`}
            </span>
            <time dateTime={event.at}>{formatMoment(event.at)}</time>
          </li>
        ))}
      </ul>
    </section>
  );
}
