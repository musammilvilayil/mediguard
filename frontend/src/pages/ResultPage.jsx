import { Link, useParams } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import DetailedAnalysis from "../components/DetailedAnalysis.jsx";
import { Loaded } from "../components/Feedback.jsx";
import MatchTable from "../components/MatchTable.jsx";
import Page from "../components/Page.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import PrivatePhoto from "../components/PrivatePhoto.jsx";
import ReportSection from "../components/ReportSection.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { getCheck } from "../services/api.js";
import { formatMoment, RESULTS } from "../text.js";

export default function ResultPage() {
  const { id } = useParams();
  const request = useRequest((signal) => getCheck(id, signal), [id]);
  const { user } = useAuth();
  if (!request.data) {
    return (
      <Page title={`Check ${id}`}>
        <Loaded request={request} />
      </Page>
    );
  }
  const check = request.data;
  const { label, tone } = RESULTS[check.verification_status];
  const { usable, issues } = check.quality;

  return (
    <div className="page page-wide result">
      <title>{`${label} · MediGuard`}</title>
      <header className="outcome" data-tone={tone}>
        <ToneIcon tone={tone} />
        <div>
          <h1>{label}</h1>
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

      {issues.length > 0 && (
        <section className="retake">
          <h2>{usable ? "For a clearer photo next time" : "Take the photo again"}</h2>
          <ul className="tips">
            {issues.map((issue) => (
              <li key={issue.code}>{issue.tip}</li>
            ))}
          </ul>
        </section>
      )}

      <div className="evidence">
        <figure>
          <PrivatePhoto id={check.verification_id} />
          <figcaption>
            Check {check.verification_id}, {formatMoment(check.verification_date)}
          </figcaption>
        </figure>
        <div>
          {check.fields.length > 0 ? <MatchTable fields={check.fields} /> : <PhotoTips />}
          <section className="visual-model">
            <h2>Look of the package</h2>
            <VisualModel check={check} />
          </section>
        </div>
      </div>

      <div className="side-by-side">
        <section>
          <h2>What this result can and cannot tell you</h2>
          <p>
            MediGuard compares print with records. It cannot see what is inside the package, and a careful copy
            can carry the right name, batch number and dates. Only a laboratory or the manufacturer can confirm
            a medicine.
          </p>
        </section>

        <ReportSection check={check} user={user} onSaved={request.reload} />
      </div>
      {check.analysis && <DetailedAnalysis check={check} />}

      <p>
        <Link to="/check" className="button">
          Check another package
        </Link>
      </p>
    </div>
  );
}

function VisualModel({ check }) {
  if (!check.cnn_available) {
    return (
      <p>
        Not checked, because the visual model is not available or was not needed. Only the print was used for
        this result.
      </p>
    );
  }
  return (
    <p>
      The visual model gave a score of {Number(check.cnn_score).toFixed(2)} on a scale from 0 to 1.{" "}
      {check.cnn_meaning}
    </p>
  );
}
