import { Link, useLocation, useParams } from "react-router";

import AiReport, { PackageFacts, reportFields } from "../../components/AiReport.jsx";
import ConfirmButton from "../../components/ConfirmButton.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import ReviewAnswer from "../../components/ReviewAnswer.jsx";
import ReviewSteps from "../../components/ReviewSteps.jsx";
import ZoomPhoto from "../../components/ZoomPhoto.jsx";
import { usePhoto } from "../../hooks/usePhoto.js";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { closeReview, getReview } from "../../services/api.js";

const NEXT = {
  PENDING: "No clinician is available at the moment. It goes to the next one who is, and you get a notification.",
  ASSIGNED: "It is with a clinician, who will look at it. You get a notification at every step.",
  IN_REVIEW: "A clinician is looking at it now.",
  RESPONSE_SENT: "The answer is below. Close the request when you have read it.",
  CLOSED: "This request is closed.",
};

export default function MyReviewPage() {
  const { number } = useParams();
  const { state } = useLocation();
  const request = useRequest((signal) => getReview(number, signal), [number]);
  return (
    <Page title={`Expert review ${number}`} intro={request.data?.medicine_name}>
      {state?.sent && (
        <p className="note" role="status">
          Your request was sent. Its number is <strong>{number}</strong>.
        </p>
      )}
      <Loaded request={request}>{(review) => <Review review={review} onChanged={request.reload} />}</Loaded>
      <p>
        <Link to="/my-reviews">All my expert reviews</Link>
      </p>
    </Page>
  );
}

function Review({ review, onChanged }) {
  const { photo } = usePhoto(review.verification_id);
  const close = useSubmit(closeReview);
  const report = review.ai_report;
  return (
    <>
      <section>
        <ReviewSteps review={review} />
        <p>{NEXT[review.status]}</p>
        {review.can_close && (
          <ConfirmButton
            label="Close this request"
            question="Close it? You can still read everything."
            confirmLabel="Close request"
            cancelLabel="Keep it open"
            busy={close.busy}
            onConfirm={async () => (await close.submit(review.review_number)) && onChanged()}
          />
        )}
        <ErrorNote error={close.error} />
      </section>
      {review.response && (
        <section>
          <h2>Answer of the clinician</h2>
          <ReviewAnswer response={review.response} />
        </section>
      )}
      <div className="case">
        <section>
          <h2>Your package</h2>
          {photo ? (
            <ZoomPhoto src={photo.url} alt="Your package" fields={reportFields(report)} />
          ) : (
            <p className="photo-empty">The photo is loading, or is no longer stored.</p>
          )}
          <PackageFacts report={report} />
          {review.consumer_message && (
            <div>
              <h3>What you wrote</h3>
              <p className="written">{review.consumer_message}</p>
            </div>
          )}
        </section>
        <section>
          <h2>Original AI report</h2>
          <AiReport report={report} photo={photo} />
        </section>
      </div>
    </>
  );
}
