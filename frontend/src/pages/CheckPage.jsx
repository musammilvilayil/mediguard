import { useEffect, useState, ViewTransition } from "react";

import CheckSteps from "../components/CheckSteps.jsx";
import { ErrorNote } from "../components/Feedback.jsx";
import MarkedPhoto from "../components/MarkedPhoto.jsx";
import Page from "../components/Page.jsx";
import PhotoButtons, { problemWith } from "../components/PhotoButtons.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import SampleNotice from "../components/SampleNotice.jsx";
import SamplePhotos from "../components/SamplePhotos.jsx";
import { useCheck } from "../hooks/useCheck.js";
import { takeChosen } from "../services/recent.js";

export default function CheckPage() {
  const [photo, setPhoto] = useState(null);
  const [dropProblem, setDropProblem] = useState(null);
  const preview = usePreview(photo);
  const { start, busy, step, error, clearError } = useCheck();

  function choose(file) {
    setDropProblem(null);
    clearError();
    setPhoto(file);
    window.scrollTo({ top: 0 });
  }
  useEffect(() => {
    const file = takeChosen();
    if (file) setPhoto(file);
  }, []);

  const drop = {
    onDragOver: (event) => event.preventDefault(),
    onDrop: (event) => {
      event.preventDefault();
      const file = event.dataTransfer.files?.[0];
      if (!file || busy) return;
      const problem = problemWith(file);
      if (problem) setDropProblem(problem);
      else choose(file);
    },
  };

  if (!photo) {
    return (
      <Page title="Check a package">
        <div className="viewfinder" {...drop}>
          <p className="lead">
            Fit the side with the batch number and dates in the photo. Hold the phone straight above it.
          </p>
          <PhotoButtons onChoose={choose} />
          {dropProblem && (
            <p className="field-error" role="alert">
              {dropProblem}
            </p>
          )}
        </div>
        <SamplePhotos onChoose={choose} />
        <div className="columns">
          <PhotoTips />
          <section>
            <h2>Who sees your photo</h2>
            <p>
              You and the admins. If the result is suspicious, pharmacists and healthcare professionals with a
              MediGuard account can also see the photo and the result, without your name.
            </p>
          </section>
        </div>
        <SampleNotice />
      </Page>
    );
  }

  return (
    <Page title={busy ? "Checking…" : "Check a package"} heading={busy ? "Checking your photo" : "Can you read the print?"}>
      <div className="checking" data-busy={busy} {...drop}>
        {preview && (
          <ViewTransition name="checked-photo" share="photo-moves" default="none">
            <MarkedPhoto src={preview} alt="The photo you chose" scanning={busy} />
          </ViewTransition>
        )}
        <div>
          {busy ? (
            <CheckSteps step={step} />
          ) : (
            <>
              {error ? (
                <ErrorNote error={error} onRetry={error.retryable ? () => start(photo) : undefined} />
              ) : (
                <>
                  <p className="lead">
                    If you can read the name, batch number and dates here, MediGuard most likely can too.
                  </p>
                  <button type="button" className="main-action big" onClick={() => start(photo)}>
                    Check this package
                  </button>
                </>
              )}
              <PhotoButtons onChoose={choose} again />
              {dropProblem && (
                <p className="field-error" role="alert">
                  {dropProblem}
                </p>
              )}
              <button type="button" className="link" onClick={() => setPhoto(null)}>
                Start over
              </button>
            </>
          )}
        </div>
      </div>
    </Page>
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
