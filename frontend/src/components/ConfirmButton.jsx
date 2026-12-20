import { useRef, useState } from "react";

/** Asks once more before something is deleted. The question stays next to the button. */
export default function ConfirmButton({ label, question, confirmLabel, onConfirm, busy }) {
  const [asking, setAsking] = useState(false);
  const opener = useRef(null);

  function cancel() {
    setAsking(false);
    requestAnimationFrame(() => opener.current?.focus());
  }

  if (!asking) {
    return (
      <button type="button" ref={opener} className="quiet" onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <div className="confirm" role="group" aria-label={question}>
      <p>{question}</p>
      <button type="button" className="danger" disabled={busy} onClick={onConfirm}>
        {confirmLabel}
      </button>
      <button type="button" className="quiet" onClick={cancel} autoFocus>
        Keep it
      </button>
    </div>
  );
}
