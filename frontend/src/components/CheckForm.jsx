import { useCallback, useState } from "react";
import { useNavigate } from "react-router";

import { useSubmit } from "../hooks/useSubmit.js";
import { checkPackage } from "../services/api.js";
import { ErrorNote } from "./Feedback.jsx";
import PhotoPicker from "./PhotoPicker.jsx";

/** Choose a photo, send it, and open the result. The photo stays here if something fails. */
export default function CheckForm({ showSamples = false }) {
  const [photo, setPhoto] = useState(null);
  const [sent, setSent] = useState(0);
  const navigate = useNavigate();

  const { submit, busy, error, clearError } = useSubmit(
    useCallback(
      async (file) => {
        setSent(0);
        const result = await checkPackage(file, setSent);
        navigate(`/checks/${result.verification_id}`);
      },
      [navigate],
    ),
  );

  return (
    <form
      className="check-form"
      onSubmit={(event) => {
        event.preventDefault();
        submit(photo);
      }}
    >
      <PhotoPicker
        photo={photo}
        disabled={busy}
        showSamples={showSamples}
        onChange={(next) => {
          clearError();
          setPhoto(next);
        }}
      />
      {photo && !error && (
        <button type="submit" className="big" disabled={busy}>
          {busy ? "Checking…" : "Check this package"}
        </button>
      )}
      <p className="progress" role="status">
        {busy && (
          <>
            <span className="spinner" aria-hidden="true" />
            {sent < 1
              ? "Sending the photo…"
              : "Reading the package and comparing it. This can take up to a minute."}
          </>
        )}
      </p>
      <ErrorNote error={error} onRetry={error?.retryable ? () => submit(photo) : undefined} />
    </form>
  );
}
