import { useRef, useState } from "react";

const MAX_BYTES = 10 * 1024 * 1024;

export function problemWith(file) {
  if (!["image/jpeg", "image/png"].includes(file.type)) return "Choose a JPEG or PNG photo.";
  if (file.size > MAX_BYTES) return "This photo is larger than 10 MB. Choose a smaller one.";
  return null;
}

/** The camera and file buttons. Calls onChoose with a photo that can be sent. */
export default function PhotoButtons({ onChoose, again = false, disabled }) {
  const [problem, setProblem] = useState(null);
  const camera = useRef(null);
  const file = useRef(null);

  function chosen(event) {
    const photo = event.target.files?.[0];
    event.target.value = ""; // so the same file can be chosen again
    if (!photo) return;
    const found = problemWith(photo);
    setProblem(found);
    if (!found) onChoose(photo);
  }

  return (
    <>
      <div className="actions">
        <button
          type="button"
          className={again ? "quiet" : "main-action big"}
          disabled={disabled}
          onClick={() => camera.current.click()}
        >
          {again ? "Take another photo" : "Take a photo"}
        </button>
        <button
          type="button"
          className={again ? "quiet" : "quiet big"}
          disabled={disabled}
          onClick={() => file.current.click()}
        >
          {again ? "Choose another file" : "Choose a file"}
        </button>
      </div>
      <input
        ref={camera}
        type="file"
        accept="image/*"
        capture="environment"
        hidden
        onChange={chosen}
        aria-label="Take a photo"
      />
      <input
        ref={file}
        type="file"
        accept="image/jpeg,image/png"
        hidden
        onChange={chosen}
        aria-label="Choose a photo file"
      />
      {problem && (
        <p className="field-error" role="alert">
          {problem}
        </p>
      )}
    </>
  );
}
