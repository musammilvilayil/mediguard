import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { useSubmit } from "../hooks/useSubmit.js";
import { requestReview } from "../services/api.js";
import { forgetPending, keepPending } from "../services/pending.js";
import { EXPERT_REVIEWS } from "../utils/text.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

/** Asks a healthcare professional to look at a suspicious package. */
export default function ExpertReviewOffer({ check, user, role }) {
  const review = check.expert_review;
  if (review) {
    const to = { ADMIN: "/admin/reviews", HEALTHCARE_PROFESSIONAL: "/reviews" }[role] ?? "/my-reviews";
    return (
      <section className="expert-offer">
        <h2>Expert review {review.review_number}</h2>
        <p>
          {EXPERT_REVIEWS[review.status]}. <Link to={`${to}/${review.review_number}`}>Open the request</Link>
        </p>
      </section>
    );
  }
  if (user && !check.is_owner) return null;
  return (
    <section className="expert-offer">
      <h2>Concerned about this medicine?</h2>
      <p>
        Submit the package for professional review.
        {user
          ? " The photo and this result are sent along. You see the answer under “My Expert Reviews”."
          : " You need a free account for the answer. The photo and this result are kept, so you do not upload anything again."}
      </p>
      <RequestForm id={check.verification_id} user={user} />
    </section>
  );
}

export function RequestForm({ id, user, start = "" }) {
  const [message, setMessage] = useState(start);
  const navigate = useNavigate();
  const { submit, busy, error } = useSubmit(requestReview);

  async function send(event) {
    event.preventDefault();
    if (!user) {
      keepPending(id, message);
      navigate("/register", { state: { from: `/request-review/${id}` } });
      return;
    }
    const review = await submit(id, message);
    if (!review) return;
    forgetPending();
    navigate(`/my-reviews/${review.review_number}`, { state: { sent: true } });
  }

  return (
    <form onSubmit={send}>
      <FormField
        label="What worries you? (optional)"
        as="textarea"
        rows={2}
        maxLength={1000}
        value={message}
        onChange={(event) => setMessage(event.target.value)}
      />
      <ErrorNote error={error} />
      <button type="submit" className="main-action big" disabled={busy}>
        {busy ? "Sending…" : "Request Expert Review"}
      </button>
    </form>
  );
}
