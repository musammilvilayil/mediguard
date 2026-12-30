import { useEffect, useState, ViewTransition } from "react";
import { Link } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import CheckSteps from "../../components/CheckSteps.jsx";
import DetailsForm from "../../components/DetailsForm.jsx";
import { ErrorNote } from "../../components/Feedback.jsx";
import MarkedPhoto from "../../components/MarkedPhoto.jsx";
import PackBox from "../../components/PackBox.jsx";
import Page from "../../components/Page.jsx";
import PhotoButtons, { problemWith } from "../../components/PhotoButtons.jsx";
import PhotoTips from "../../components/PhotoTips.jsx";
import SampleNotice from "../../components/SampleNotice.jsx";
import SamplePhotos from "../../components/SamplePhotos.jsx";
import { useCheck, useReading } from "../../hooks/useCheck.js";
import { useFeatures } from "../../hooks/useFeatures.js";
import { SAMPLOMOL } from "../../utils/packs.js";
import { takeChosen } from "../../services/recent.js";
import { count, FIELDS } from "../../utils/text.js";

/** Photo first: the app reads it, fills in the form, and checks it once you agree. */
export default function CheckPage() {
  const [photo, setPhoto] = useState(null);
  const [dropProblem, setDropProblem] = useState(null);
  const [pointed, setPointed] = useState(null);
  const preview = usePreview(photo);
  const reading = useReading();
  const check = useCheck();
  const found = reading.read?.file === photo ? reading.read?.found : null;

  function choose(file) {
    setDropProblem(null);
    setPointed(null);
    check.clearError();
    setPhoto(file);
    reading.start(file);
    window.scrollTo({ top: 0 });
  }
  function remove() {
    setPhoto(null);
    setPointed(null);
    check.clearError();
    window.scrollTo({ top: 0 });
  }
  useEffect(() => {
    const file = takeChosen();
    if (file) choose(file);
  }, []);

  const drop = {
    onDragOver: (event) => event.preventDefault(),
    onDrop: (event) => {
      event.preventDefault();
      const file = event.dataTransfer.files?.[0];
      if (!file || reading.busy || check.busy) return;
      const problem = problemWith(file);
      if (problem) setDropProblem(problem);
      else choose(file);
    },
  };

  if (!photo) return <Choose onChoose={choose} drop={drop} problem={dropProblem} />;

  const retry = (
    <section className="retry">
      <h2>Retry with another image</h2>
      <PhotoButtons onChoose={choose} again disabled={check.busy} />
      <button type="button" className="quiet" disabled={check.busy} onClick={remove}>
        Remove this photo
      </button>
      {dropProblem && (
        <p className="field-error" role="alert">
          {dropProblem}
        </p>
      )}
    </section>
  );
  return (
    <Page title={reading.busy ? "Reading…" : "AI Medicine Verification"} heading={headingFor(reading, found)}>
      <div className="checking" data-busy={reading.busy} data-read={found ? "" : undefined} {...drop}>
        {preview && (
          <ViewTransition name="checked-photo" share="photo-moves" default="none">
            <MarkedPhoto
              src={preview}
              alt="The photo you chose"
              scanning={reading.busy}
              fields={marks(found)}
              stage="read"
              active={pointed}
            />
          </ViewTransition>
        )}
        <div>
          {reading.busy && <CheckSteps step={reading.step} />}
          {reading.error && (
            <>
              <ErrorNote
                error={reading.error}
                onRetry={reading.error.retryable ? () => reading.start(photo) : undefined}
              />
              {retry}
            </>
          )}
          {found && (
            <DetailsForm
              key={preview}
              found={found}
              check={check}
              onVerify={(fields) => check.start(photo, fields)}
              onPoint={setPointed}
            >
              {retry}
            </DetailsForm>
          )}
        </div>
      </div>
    </Page>
  );
}

function headingFor({ busy, error }, found) {
  if (busy) return "Reading your photo";
  if (error) return "The photo was not read";
  if (!found) return "AI Medicine Verification";
  if (found.explanation) return "This photo cannot be used";
  const read = Object.values(found.fields).filter(Boolean).length;
  return read === 0 ? "Nothing could be read" : `${count(read, "detail")} found. Are they right?`;
}

const marks = (found) =>
  Object.keys(FIELDS)
    .filter((name) => found?.fields[name])
    .map((name) => ({ field: name, area: found.fields[name].area }));

function Choose({ onChoose, drop, problem }) {
  const { user } = useAuth();
  const { gemini, anonymous_hours: hours } = useFeatures();
  return (
    <div className="page">
      <title>AI Medicine Verification · MediGuard</title>
      <div className="choose" {...drop}>
        <div>
          <h1>AI Medicine Verification</h1>
          <p className="lead">
            A photo of the package is read, compared with the records and checked for signs that do not fit.
          </p>
          <PhotoButtons onChoose={onChoose} />
          {problem && (
            <p className="field-error" role="alert">
              {problem}
            </p>
          )}
        </div>
        <div className="frame">
          <PackBox
            box={SAMPLOMOL}
            marked={["name", "batch", "made", "expires"]}
            label="A sample box. Its name, batch number, manufacturing date and expiry date are marked."
          />
          <p>Fit the name, the batch number and the dates in one photo. Hold the phone straight above it.</p>
        </div>
      </div>
      <SamplePhotos onChoose={onChoose} />
      <div className="columns">
        <PhotoTips />
        <section>
          <h2>Who sees your photo</h2>
          <p>
            You and the admins. If you ask for an expert review of a suspicious package, the healthcare professional
            who gets it sees the photo, the result, your name and how to reach you.
          </p>
          {!user && (
            <p>
              You do not need an account. Without one, you can open the result in this browser tab for {hours}{" "}
              hours. <Link to="/register">With an account</Link>, all your verifications stay in one list.
            </p>
          )}
          {gemini && (
            <p>
              <strong>Photos also go to Google.</strong> Gemini gives a second opinion on each photo. It gets the
              photo only, and nothing about you.
            </p>
          )}
        </section>
      </div>
      <SampleNotice />
    </div>
  );
}

function usePreview(photo) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    if (!photo) {
      setUrl(null);
      return undefined;
    }
    const created = URL.createObjectURL(photo);
    setUrl(created);
    return () => URL.revokeObjectURL(created);
  }, [photo]);
  return url;
}
