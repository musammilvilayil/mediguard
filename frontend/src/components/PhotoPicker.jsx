import { useEffect, useRef, useState } from "react";

const MAX_BYTES = 10 * 1024 * 1024;

const SAMPLES = [
  ["matches-records", "Matches the records"],
  ["wrong-expiry-date", "Wrong expiry date"],
  ["unknown-batch", "Batch not in the records"],
  ["blurry", "Blurry photo"],
];

function problemWith(file) {
  if (!["image/jpeg", "image/png"].includes(file.type)) return "Choose a JPEG or PNG photo.";
  if (file.size > MAX_BYTES) return "This photo is larger than 10 MB. Choose a smaller one.";
  return null;
}

/** Camera, file and sample buttons with a preview. Calls onChange with a File, or null. */
export default function PhotoPicker({ photo, onChange, disabled, showSamples }) {
  const [problem, setProblem] = useState(null);
  const [preview, setPreview] = useState(null);
  const camera = useRef(null);
  const file = useRef(null);

  useEffect(() => {
    if (!photo) {
      setPreview(null);
      return undefined;
    }
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  function choose(chosen) {
    if (!chosen) return;
    const found = problemWith(chosen);
    setProblem(found);
    onChange(found ? null : chosen);
  }

  function chooseFrom(event) {
    choose(event.target.files?.[0]);
    event.target.value = ""; // so the same file can be chosen again
  }

  async function chooseSample(name) {
    try {
      const response = await fetch(`/samples/${name}.jpg`);
      if (!response.ok) throw new Error("missing");
      choose(new File([await response.blob()], `${name}.jpg`, { type: "image/jpeg" }));
    } catch {
      setProblem("The sample photo could not be loaded. Try again.");
    }
  }

  return (
    <div className="picker">
      <div
        className="picker-view"
        data-empty={!preview}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault();
          if (!disabled) choose(event.dataTransfer.files?.[0]);
        }}
      >
        {preview ? (
          <img src={preview} alt="The photo you chose" />
        ) : (
          <p>
            Fit the side with the batch number and dates in the photo. Hold the phone straight above it.
          </p>
        )}
      </div>
      <div className="picker-actions">
        <button
          type="button"
          className={photo ? "quiet" : undefined}
          disabled={disabled}
          onClick={() => camera.current.click()}
        >
          {photo ? "Take another photo" : "Take a photo"}
        </button>
        <button type="button" className="quiet" disabled={disabled} onClick={() => file.current.click()}>
          {photo ? "Choose another file" : "Choose a file"}
        </button>
      </div>
      <input
        ref={camera}
        type="file"
        accept="image/*"
        capture="environment"
        hidden
        onChange={chooseFrom}
        aria-label="Take a photo"
      />
      <input
        ref={file}
        type="file"
        accept="image/jpeg,image/png"
        hidden
        onChange={chooseFrom}
        aria-label="Choose a photo file"
      />
      {problem && (
        <p className="field-error" role="alert">
          {problem}
        </p>
      )}
      {showSamples && (
        <fieldset className="samples" disabled={disabled}>
          <legend>No package at hand? Try a sample photo</legend>
          <div>
            {SAMPLES.map(([name, label]) => (
              <button key={name} type="button" onClick={() => chooseSample(name)}>
                <img src={`/samples/${name}-small.jpg`} alt="" width="200" height="120" loading="lazy" />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}
    </div>
  );
}
