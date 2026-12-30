import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import { RequestForm } from "../../components/ExpertReviewOffer.jsx";
import { ErrorNote, Loading } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import { useSubmit } from "../../hooks/useSubmit.js";
import { requestReview } from "../../services/api.js";
import { forgetPending, pendingFor } from "../../services/pending.js";
import { verificationCode } from "../../utils/text.js";

/** Goes on where a visitor stopped to create an account: the request is sent by itself. */
export default function RequestReviewPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [message] = useState(() => pendingFor(id));
  const { submit, error } = useSubmit(requestReview);

  useEffect(() => {
    if (message === null) return;
    submit(id, message).then((review) => {
      if (!review) return;
      forgetPending();
      navigate(`/my-reviews/${review.review_number}`, { replace: true, state: { sent: true } });
    });
  }, [id, message, submit, navigate]);

  return (
    <Page title="Request Expert Review" intro={`For verification ${verificationCode(id)}`} narrow>
      {message !== null && !error && <Loading>Sending your request…</Loading>}
      <ErrorNote error={error} />
      {(message === null || error) && <RequestForm id={id} user={user} start={message ?? ""} />}
      <p>
        <Link to={`/checks/${id}`}>Back to the verification</Link>
      </p>
    </Page>
  );
}
