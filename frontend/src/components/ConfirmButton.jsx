import { useRef, useState } from "react";

/** Asks once more before something that cannot be undone. The question stays next to the button. */
export default function ConfirmButton({
  label,
  question,
  confirmLabel,
  cancelLabel = "Keep it",
  className = "quiet",
  confirmClass = "danger",
  onConfirm,
  busy,
}) {
  const [asking, setAsking] = useState(false);
  const opener = useRef(null);

  function cancel() {
    setAsking(false);
    requestAnimationFrame(() => opener.current?.focus());
  }

  if (!asking) {
    return (
      <button type="button" ref={opener} className={className} disabled={busy} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <div className="confirm" role="group" aria-label={question}>
      <p>{question}</p>
      <button
        type="button"
        className={confirmClass}
        disabled={busy}
        onClick={async () => {
          await onConfirm();
          setAsking(false);
        }}
      >
        {confirmLabel}
      </button>
      <button type="button" className="quiet" onClick={cancel} autoFocus>
        {cancelLabel}
      </button>
    </div>
  );
}
