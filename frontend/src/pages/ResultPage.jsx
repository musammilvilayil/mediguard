import { useState, ViewTransition } from "react";
import { Link, useLocation, useParams } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Comparison from "../components/Comparison.jsx";
import ExternalReference from "../components/ExternalReference.jsx";
import { Loaded } from "../components/Feedback.jsx";
import Findings from "../components/Findings.jsx";
import HowChecked from "../components/HowChecked.jsx";
import MarkedPhoto from "../components/MarkedPhoto.jsx";
import MatchedRecord from "../components/MatchedRecord.jsx";
import NotesSection from "../components/NotesSection.jsx";
import Page from "../components/Page.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import ReportSection from "../components/ReportSection.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";
import { usePhoto } from "../hooks/usePhoto.js";
import { useRequest } from "../hooks/useRequest.js";
import { getCheck } from "../services/api.js";
import { recentCheck } from "../services/recent.js";
import { formatDay, formatMoment, RESULTS, STAFF } from "../text.js";

export default function ResultPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const request = useRequest((signal) => getCheck(id, signal), [id], recentCheck(id)?.check);
  if (!user && request.error?.code === "verification_not_found") return <NotYours id={id} />;
  if (!request.data) {
    return (
      <Page title={`Check ${id}`}>
        <Loaded request={request} />
      </Page>
    );
  }
  return <Result check={request.data} user={user} onChanged={request.reload} />;
}

function NotYours({ id }) {
  const location = useLocation();
  return (
    <Page title={`Check ${id}`} heading="This check cannot be opened here" narrow>
      <p>
        If it was made with an account, sign in to see it. A check without an account opens only in the browser
        tab that made it, and only for a day.
      </p>
      <p className="actions">
        <Link to="/login" state={{ from: location }} className="button">
          Sign in
        </Link>
        <Link to="/check" className="button quiet">
          Check a package
        </Link>
      </p>
    </Page>
  );
}

function Result({ check, user, onChanged }) {
  const { photo, missing } = usePhoto(check.cleared ? null : check.verification_id);
  const [pointed, setPointed] = useState(null);
  const { label, tone } = RESULTS[check.verification_status];
  const { usable, issues } = check.quality;
  const staff = STAFF.includes(user?.role);
  // The strength and the manufacturer are extra: without them on the photo there is nothing to show.
  const fields = [...check.fields, ...check.other_fields.filter((field) => field.read)];

  return (
    <div className="page result" data-tone={tone}>
      <title>{`${label} · MediGuard`}</title>
      <header className="band verdict">
        <div>
          <h1>
            <ToneIcon tone={tone} />
            {label}
          </h1>
          <p className="lead">{check.explanation}</p>
          <p className="what-next">
            <strong>What to do next</strong>
            {check.recommendation}
          </p>
        </div>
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
            Check {check.verification_id}, {formatMoment(check.verification_date)}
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

      <div className="result-details">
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
        {fields.length > 0 && !check.cleared && (
          <section>
            <h2>Print and record</h2>
            <Comparison
              fields={fields}
              photo={photo}
              edited={check.fields_edited_by_user}
              onPoint={setPointed}
            />
            <MatchedRecord record={check.record} />
          </section>
        )}
        {fields.length === 0 && !check.cleared && <PhotoTips />}
        <p>
          <Link to="/check" className="button main-action big">
            {usable || check.cleared ? "Check another package" : "Retry with another image"}
          </Link>
        </p>
        {staff && <NotesSection check={check} onSaved={onChanged} />}
        <ReportSection check={check} user={user} onSaved={onChanged} />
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
              a report about this check is still open. The result stays.
            </p>
          )}
          {!user && (
            <p>
              You can open this page in this browser tab until tomorrow.{" "}
              <Link to="/register">Create an account</Link> to keep the checks you make from now on.
            </p>
          )}
        </section>
      </div>
      {!check.cleared && <HowChecked check={check} />}
      {!check.cleared && check.ocr_medicine_name && <ExternalReference check={check} />}
    </div>
  );
}
