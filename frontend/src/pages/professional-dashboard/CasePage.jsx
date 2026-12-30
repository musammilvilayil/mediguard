import { useState } from "react";
import { Link, useParams } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import AiReport, { PackageFacts, reportFields } from "../../components/AiReport.jsx";
import ConfirmButton from "../../components/ConfirmButton.jsx";
import Facts from "../../components/Facts.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import ReviewAnswer from "../../components/ReviewAnswer.jsx";
import ReviewSteps from "../../components/ReviewSteps.jsx";
import ZoomPhoto from "../../components/ZoomPhoto.jsx";
import { usePhoto } from "../../hooks/usePhoto.js";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import {
  assignReview,
  closeReview,
  getProfessionals,
  getReview,
  saveDraft,
  sendResponse,
  startReview,
} from "../../services/api.js";
import { count, EXPERT_REVIEWS, formatMoment, OBSERVATIONS } from "../../utils/text.js";

const NEEDED = ["package_observations", "professional_assessment"];
const HINTS = {
  package_observations: "What you see on the package: print, seal, colours, damage.",
  identified_discrepancies: "What does not fit, and compared with what.",
  professional_assessment: "What you conclude from it, and how sure you are.",
  recommendations: "What the person should do next.",
};
const DONE = {
  submitted: "sent the request",
  assigned: "assigned it",
  reassigned: "assigned it to somebody else",
  started: "began the review",
  answered: "sent the answer",
  closed: "closed it",
};

/** One request: the package, the report of the software, and the professional's own words. */
export default function CasePage() {
  const { number } = useParams();
  const { role } = useAuth();
  const admin = role === "ADMIN";
  const request = useRequest((signal) => getReview(number, signal), [number]);
  return (
    <Page title={`Expert review ${number}`} intro={request.data?.medicine_name}>
      <Loaded request={request}>
        {(review) => <Case key={review.status} review={review} admin={admin} onChanged={request.reload} />}
      </Loaded>
      <p>
        <Link to={admin ? "/admin/reviews" : "/reviews"}>All requests</Link>
      </p>
    </Page>
  );
}

function Case({ review, admin, onChanged }) {
  const { photo } = usePhoto(review.verification_id);
  const report = review.ai_report;
  return (
    <>
      <ReviewSteps review={review} />
      {admin && <Management review={review} onChanged={onChanged} />}
      <div className="case">
        <section className="case-photo">
          <h2>The package</h2>
          {photo ? (
            <ZoomPhoto src={photo.url} alt="The package" fields={reportFields(report)} />
          ) : (
            <p className="photo-empty">The photo is loading, or is no longer stored.</p>
          )}
          <PackageFacts report={report} />
          <h3>Sent by</h3>
          <Facts
            rows={[
              ["Name", review.consumer.full_name],
              ["Email", review.consumer.email],
              ["Contact number", review.consumer.phone],
              ["Sent on", formatMoment(review.submitted_at)],
              ["Message", review.consumer_message],
            ]}
            missing="Not given"
          />
        </section>
        <div className="stack">
          <section>
            <h2>AI verification report</h2>
            <AiReport report={report} photo={photo} complete />
          </section>
          <section>
            <h2>Professional observations</h2>
            {review.can_answer ? (
              <Observations review={review} onChanged={onChanged} />
            ) : review.response ? (
              <ReviewAnswer response={review.response} />
            ) : (
              <p>There is no answer yet.</p>
            )}
          </section>
        </div>
      </div>
      {admin && review.activity.length > 0 && (
        <section>
          <h2>What happened</h2>
          <ol className="activity log">
            {review.activity.map((entry, index) => (
              <li key={index}>
                <span>
                  <strong>{entry.by ?? "Somebody"}</strong> {DONE[entry.action] ?? entry.action}
                  {entry.note && <span className="aside"> {entry.note}</span>}
                </span>
                <time dateTime={entry.at}>{formatMoment(entry.at)}</time>
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  );
}

function Observations({ review, onChanged }) {
  const number = review.review_number;
  const [form, setForm] = useState(() =>
    Object.fromEntries(Object.keys(OBSERVATIONS).map((name) => [name, review.response?.[name] ?? ""])),
  );
  const [saved, setSaved] = useState("");
  const { submit, busy, error } = useSubmit((action, ...values) => action(number, ...values));

  if (review.status === "ASSIGNED" && !review.response) {
    return (
      <>
        <p>Look at the package and the report first. The person gets a message when you begin.</p>
        <ErrorNote error={error} />
        <button
          type="button"
          className="main-action big"
          disabled={busy}
          onClick={async () => (await submit(startReview)) && onChanged()}
        >
          {busy ? "Starting…" : "Start the review"}
        </button>
      </>
    );
  }
  const complete = NEEDED.every((name) => form[name].trim());
  return (
    <form
      className="observations"
      onSubmit={async (event) => {
        event.preventDefault();
        setSaved("");
        if (await submit(saveDraft, form)) setSaved("Draft saved. Only you can read it.");
      }}
    >
      <p>These are your own words. They are shown apart from the AI report, which stays as it is.</p>
      {Object.entries(OBSERVATIONS).map(([name, label]) => (
        <FormField
          key={name}
          label={NEEDED.includes(name) ? label : `${label} (optional)`}
          hint={HINTS[name]}
          as="textarea"
          rows={name === "additional_remarks" ? 2 : 4}
          maxLength={5000}
          value={form[name]}
          error={error?.fields[name]}
          onChange={(event) => {
            setSaved("");
            setForm({ ...form, [name]: event.target.value });
          }}
        />
      ))}
      <ErrorNote error={error} />
      <p role="status" className={saved ? "note" : "visually-hidden"}>
        {saved}
      </p>
      <div className="actions">
        <button type="submit" className="quiet" disabled={busy}>
          Save Draft
        </button>
        {complete ? (
          <ConfirmButton
            label="Send Response to User"
            className=""
            question="Send it? It cannot be changed afterwards."
            confirmLabel="Send response"
            confirmClass="main-action"
            cancelLabel="Go on writing"
            busy={busy}
            onConfirm={async () => (await submit(sendResponse, form)) && onChanged()}
          />
        ) : (
          <button type="button" disabled>
            Send Response to User
          </button>
        )}
      </div>
      {!complete && (
        <p className="aside">To send it, fill in the package observations and the professional assessment.</p>
      )}
    </form>
  );
}

/** Assigning, reassigning and closing, for admins. */
function Management({ review, onChanged }) {
  const people = useRequest(getProfessionals, []);
  const [chosen, setChosen] = useState("");
  const [note, setNote] = useState("");
  const { submit, busy, error } = useSubmit((action, ...values) => action(review.review_number, ...values));
  const open = ["PENDING", "ASSIGNED", "IN_REVIEW"].includes(review.status);
  const reassigning = review.status !== "PENDING";
  return (
    <section className="panel">
      <h2>
        {EXPERT_REVIEWS[review.status]}
        {review.professional_name && `, ${review.professional_name}`}
      </h2>
      {open && (
        <form
          className="record-form"
          onSubmit={async (event) => {
            event.preventDefault();
            if (await submit(assignReview, Number(chosen), note)) onChanged();
          }}
        >
          <FormField
            label={reassigning ? "Give it to somebody else" : "Healthcare professional"}
            as="select"
            required
            value={chosen}
            onChange={(event) => setChosen(event.target.value)}
          >
            <option value="">Choose…</option>
            {people.data
              ?.filter((person) => person.is_active && person.approval_status === "APPROVED")
              .filter((person) => person.full_name !== review.professional_name)
              .map((person) => (
                <option key={person.user_id} value={person.user_id}>
                  {person.full_name}, {count(person.open, "open request")}
                </option>
              ))}
          </FormField>
          <FormField
            label="Note (optional)"
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
          />
          <div className="actions">
            <button type="submit" disabled={busy}>
              {busy ? "Saving…" : reassigning ? "Reassign" : "Assign"}
            </button>
          </div>
          {reassigning && (
            <p className="aside">A draft of the present professional is deleted when you reassign the request.</p>
          )}
        </form>
      )}
      <ErrorNote error={error} />
      {review.can_close && (
        <CloseForm
          needsReason={!review.response?.sent_at}
          busy={busy}
          onClose={async (reason) => (await submit(closeReview, reason)) && onChanged()}
        />
      )}
    </section>
  );
}

function CloseForm({ needsReason, busy, onClose }) {
  const [reason, setReason] = useState("");
  return (
    <details>
      <summary>Close the request</summary>
      <form
        className="narrow-form"
        onSubmit={(event) => {
          event.preventDefault();
          onClose(reason);
        }}
      >
        <FormField
          label={needsReason ? "Reason, which the person can read" : "Note (optional)"}
          required={needsReason}
          maxLength={500}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
        <button type="submit" className="quiet" disabled={busy}>
          Close request
        </button>
      </form>
    </details>
  );
}
