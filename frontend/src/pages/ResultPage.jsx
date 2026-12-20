import { useState, ViewTransition } from "react";
import { Link, useParams } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Comparison from "../components/Comparison.jsx";
import DetailedAnalysis from "../components/DetailedAnalysis.jsx";
import { Loaded } from "../components/Feedback.jsx";
import MarkedPhoto from "../components/MarkedPhoto.jsx";
import Page from "../components/Page.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import ReportSection from "../components/ReportSection.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";
import { usePhoto } from "../hooks/usePhoto.js";
import { useRequest } from "../hooks/useRequest.js";
import { getCheck } from "../services/api.js";
import { recentCheck } from "../services/recent.js";
import { formatDay, formatMoment, RESULTS } from "../text.js";

export default function ResultPage() {
  const { id } = useParams();
  const request = useRequest((signal) => getCheck(id, signal), [id], recentCheck(id)?.check);
  if (!request.data) {
    return (
      <Page title={`Check ${id}`}>
        <Loaded request={request} />
      </Page>
    );
  }
  return <Result check={request.data} onChanged={request.reload} />;
}

function Result({ check, onChanged }) {
  const { user } = useAuth();
  const { photo, missing } = usePhoto(check.cleared ? null : check.verification_id);
  const [pointed, setPointed] = useState(null);
  const { label, tone } = RESULTS[check.verification_status];
  const { usable, issues } = check.quality;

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
          {check.warnings.length > 0 && (
            <ul>
              {check.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
        </div>
      </header>

      <div className="result-photo">
        <figure>
        {photo ? (
          <ViewTransition name="checked-photo" share="photo-moves" default="none">
            <MarkedPhoto src={photo.url} alt="The checked package" fields={check.fields} active={pointed} />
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
        {check.fields.length > 0 && !check.cleared && (
          <section>
            <h2>Print and record</h2>
            <Comparison fields={check.fields} photo={photo} onPoint={setPointed} />
          </section>
        )}
        {check.fields.length === 0 && !check.cleared && <PhotoTips />}
        <p>
          <Link to="/check" className="button main-action big">
            {usable || check.cleared ? "Check another package" : "Take a new photo"}
          </Link>
        </p>

        <section>
          <h2>What this result can tell you</h2>
          <p>
            MediGuard compares print with records. It cannot see what is inside the package, and a careful copy
            can carry the right name, batch number and dates. Only a laboratory or the manufacturer can confirm
            a medicine.
          </p>
          <VisualModel check={check} />
          {check.clear_date && (
            <p>
              The photo and the text read from it are deleted on {formatDay(check.clear_date.slice(0, 10))}, unless
              a report about this check is still open. The result stays.
            </p>
          )}
        </section>
        <ReportSection check={check} user={user} onSaved={onChanged} />
      </div>
      {check.analysis && <DetailedAnalysis check={check} />}
    </div>
  );
}

function VisualModel({ check }) {
  if (!check.cnn_available) {
    return (
      <p>
        The look of the package was not checked, because the visual model is not available or was not needed.
        Only the print was used.
      </p>
    );
  }
  return (
    <p>
      The visual model gave the look of the package a score of {Number(check.cnn_score).toFixed(2)} on a scale
      from 0 to 1. {check.cnn_meaning}
    </p>
  );
}
