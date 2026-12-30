import { useRef, useState, ViewTransition } from "react";
import { Link, useLocation, useParams } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import Comparison from "../../components/Comparison.jsx";
import ExpertReviewOffer from "../../components/ExpertReviewOffer.jsx";
import ExternalReference from "../../components/ExternalReference.jsx";
import Facts from "../../components/Facts.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Findings from "../../components/Findings.jsx";
import HowChecked from "../../components/HowChecked.jsx";
import MarkedPhoto from "../../components/MarkedPhoto.jsx";
import MatchedRecord from "../../components/MatchedRecord.jsx";
import NotesSection from "../../components/NotesSection.jsx";
import Page from "../../components/Page.jsx";
import PhotoTips from "../../components/PhotoTips.jsx";
import ReportSection from "../../components/ReportSection.jsx";
import { ToneIcon } from "../../components/ResultMark.jsx";
import { usePhoto } from "../../hooks/usePhoto.js";
import { useRequest } from "../../hooks/useRequest.js";
import { getCheck } from "../../services/api.js";
import { recentCheck } from "../../services/recent.js";
import { formatDay, formatMoment, RESULTS, verificationCode } from "../../utils/text.js";

export default function ResultPage() {
  const { id } = useParams();
  const { user, role } = useAuth();
  const request = useRequest((signal) => getCheck(id, signal), [id], recentCheck(id)?.check);
  if (!user && request.error?.code === "verification_not_found") return <NotYours id={id} />;
  if (!request.data) {
    return (
      <Page title={`Verification ${verificationCode(id)}`}>
        <Loaded request={request} />
      </Page>
    );
  }
  return <Result check={request.data} user={user} role={role} onChanged={request.reload} />;
}

function NotYours({ id }) {
  const location = useLocation();
  return (
    <Page title={`Verification ${verificationCode(id)}`} heading="This verification cannot be opened here" narrow>
      <p>
        If it was made with an account, sign in to see it. A verification without an account opens only in the
        browser tab that made it, and only for a day.
      </p>
      <p className="actions">
        <Link to="/login" state={{ from: location }} className="button">
          Sign in
        </Link>
        <Link to="/check" className="button quiet">
          Verify a medicine
        </Link>
      </p>
    </Page>
  );
}

function Result({ check, user, role, onChanged }) {
  const { photo, missing } = usePhoto(check.cleared ? null : check.verification_id);
  const [pointed, setPointed] = useState(null);
  const [complete, setComplete] = useState(false);
  const details = useRef(null);
  const { label, tone } = RESULTS[check.verification_status];
  const { usable, issues } = check.quality;
  // The strength and the manufacturer are extra: without them on the photo there is nothing to show.
  const fields = [...check.fields, ...check.other_fields.filter((field) => field.read)];
  const read = Object.fromEntries([...check.fields, ...check.other_fields].map((field) => [field.field, field.read]));

  function showDetails() {
    setComplete(!complete);
    if (!complete) requestAnimationFrame(() => details.current?.scrollIntoView({ block: "start" }));
  }

  return (
    <div className="page result" data-tone={tone}>
      <title>{`${label} · MediGuard`}</title>
      <header className="verdict">
        <h1>
          <span className="status">
            <ToneIcon tone={tone} />
            {label}
          </span>{" "}
          {check.finding}
        </h1>
        <p className="lead">{check.explanation}</p>
        <p className="what-next">
          <strong>What to do next</strong>
          {check.next_step} {check.recommendation}
        </p>
      </header>

      <div className="result-photo">
        <figure>
          {photo ? (
            <ViewTransition name="checked-photo" share="photo-moves" default="none">
              <MarkedPhoto src={photo.url} alt="The checked package" fields={fields} active={pointed} />
            </ViewTransition>
          ) : (
            <p className="photo-empty">
              {check.cleared && "The photo was deleted on schedule."}
              {!check.cleared &&
                (missing ? "The photo is no longer stored, or could not be loaded." : "Loading the photo…")}
            </p>
          )}
          <figcaption>
            {verificationCode(check.verification_id)}, {formatMoment(check.verification_date)}
            {photo && (
              <>
                .{" "}
                <a href={photo.url} target="_blank" rel="noreferrer">
                  Open the photo
                </a>
              </>
            )}
          </figcaption>
        </figure>
      </div>

      {fields.length > 0 && !check.cleared && (
        <section className="page-comparison">
          <h2>Print and record</h2>
          <Comparison fields={fields} photo={photo} edited={check.fields_edited_by_user} onPoint={setPointed} />
        </section>
      )}

      <div className="result-details">
        <div className="actions result-actions">
          {!check.cleared && (
            <button type="button" aria-expanded={complete} aria-controls="complete-details" onClick={showDetails}>
              {complete ? "Hide Complete Verification Details" : "View Complete Verification Details"}
            </button>
          )}
          {!check.cleared && (
            <Link to={`/checks/${check.verification_id}/prices`} className="button quiet">
              Compare Medicine Prices
            </Link>
          )}
        </div>
        {check.verification_status === "SUSPICIOUS" && <ExpertReviewOffer check={check} user={user} role={role} />}
        <div className="stack">
          <section>
            <h2>The package</h2>
            <Facts
              missing={check.cleared ? "Deleted on schedule" : "Not read"}
              rows={[
                ["Medicine name", read.medicine_name ?? check.ocr_medicine_name],
                ["Manufacturer", read.manufacturer ?? check.record?.manufacturer],
                ["Batch number", check.ocr_batch_number && <span className="print">{check.ocr_batch_number}</span>],
                ["Manufacturing date", formatDay(check.ocr_manufacturing_date) || read.manufacturing_date],
                ["Expiry date", formatDay(check.ocr_expiry_date) || read.expiry_date],
                ["Verified on", formatMoment(check.verification_date)],
                ["Verification ID", <span className="print">{verificationCode(check.verification_id)}</span>],
              ]}
            />
            {check.medicine_id && (
              <p>
                <Link to={`/medicines/${check.medicine_id}`}>Information about this medicine</Link>
              </p>
            )}
          </section>
          {check.ingredients.length > 0 && <Ingredients check={check} />}
        </div>
        <div className="stack">
          {!check.cleared && <Findings check={check} />}
          {issues.length > 0 && !check.cleared && (
            <section>
              <h2>{usable ? "For a clearer photo next time" : "Take the photo again"}</h2>
              <ul className="tips">
                {issues.map((issue) => (
                  <li key={issue.code}>{issue.tip}</li>
                ))}
              </ul>
            </section>
          )}
          {fields.length === 0 && !check.cleared && <PhotoTips />}
          <section>
            <h2>What this result can tell you</h2>
            <p>
              MediGuard compares print with records. It cannot see what is inside the package, and a careful copy
              can carry the right name, batch number and dates. Only a laboratory or the manufacturer can confirm
              a medicine.
            </p>
            {check.clear_date && (
              <p>
                The photo and the text read from it are deleted on {formatDay(check.clear_date.slice(0, 10))}, unless
                a report about it is still open or a professional reviews it. The result stays.
              </p>
            )}
            {!user && (
              <p>
                You can open this page in this browser tab until tomorrow.{" "}
                <Link to="/register">Create an account</Link> to keep the verifications you make from now on.
              </p>
            )}
          </section>
        </div>
        <p>
          <Link to="/check" className="button main-action big">
            {usable || check.cleared ? "Verify another package" : "Retry with another image"}
          </Link>
        </p>
        {role === "ADMIN" && <NotesSection check={check} onSaved={onChanged} />}
        <ReportSection check={check} user={user} onSaved={onChanged} />
      </div>
      <div id="complete-details" ref={details} className="complete-details" hidden={!complete}>
        {complete && !check.cleared && (
          <>
            <MatchedRecord record={check.record} />
            <HowChecked check={check} />
            {check.ocr_medicine_name && <ExternalReference check={check} />}
          </>
        )}
      </div>
    </div>
  );
}

/** Useful even when there is no record of the package. */
function Ingredients({ check: { ingredients, verification_status: status } }) {
  return (
    <section className="ingredients">
      <h2>What is in this medicine</h2>
      <p className="aside">
        {status === "APPEARS_GENUINE"
          ? "From the record of this medicine."
          : "Named on the package, or in the record of this medicine. It says nothing about this package itself."}
      </p>
      <dl>
        {ingredients.map(({ name, uses, source }) => (
          <div key={name}>
            <dt>
              <Link to={`/medicines?q=${encodeURIComponent(name)}`}>{name}</Link>
            </dt>
            <dd>
              {uses ?? "There is no description of it in the medicine information yet."}
              {source && <span className="aside">Source: {source}</span>}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
