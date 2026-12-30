import { EXPERT_REVIEWS, formatMoment } from "../utils/text.js";

const TIMES = {
  PENDING: "submitted_at",
  ASSIGNED: "assigned_at",
  IN_REVIEW: "started_at",
  RESPONSE_SENT: "responded_at",
  CLOSED: "closed_at",
};
const NAMES = { ...EXPERT_REVIEWS, PENDING: "Received" };

/** How far a request is. A step that was skipped, such as after an early close, has no time. */
export default function ReviewSteps({ review }) {
  const order = Object.keys(EXPERT_REVIEWS);
  const now = order.indexOf(review.status);
  return (
    <ol className="review-steps">
      {order.map((status, index) => (
        <li
          key={status}
          data-state={index <= now ? "done" : undefined}
          aria-current={index === now ? "step" : undefined}
        >
          <span className="twin" />
          <div>
            <strong>{NAMES[status]}</strong>
            <span className="aside">
              {review[TIMES[status]] && index <= now ? formatMoment(review[TIMES[status]]) : index <= now ? "Skipped" : ""}
            </span>
          </div>
        </li>
      ))}
    </ol>
  );
}
