import { useEffect, useId, useRef, useState } from "react";

import { FIELDS } from "../text.js";
import { ErrorNote } from "./Feedback.jsx";

const READING_AGAIN = ["waiting", "quality", "detection", "ocr", "cnn", "opinion"];
const LAYOUT = ["medicine_name", "composition", "manufacturer", "batch_number", "manufacturing_date", "expiry_date"];
const EXAMPLES = { manufacturing_date: "03/2025", expiry_date: "02/2028" };
const GEMINI = {
  not_configured: "Not configured",
  skipped: "Not asked",
  failed: "No answer",
  done: "Asked",
};
// Below this the text reader itself was not sure.
const CLEAR = 0.85;

/** What the photo says, ready to be corrected. Only the final check is saved. */
export default function DetailsForm({ found, check, onVerify, onPoint, children }) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(LAYOUT.map((name) => [name, found.fields[name]?.value ?? ""])),
  );
  const heading = useRef(null);
  useEffect(() => heading.current?.focus({ preventScroll: true }), []);

  const { issues, score } = found.quality;
  const unusable = found.explanation !== null;
  const verify = (event) => {
    event.preventDefault();
    onVerify(values);
  };
  return (
    <form className="details-form" onSubmit={verify}>
      <section className="scan-note" data-unusable={unusable || undefined}>
        <h2 ref={heading} tabIndex={-1}>
          {unusable ? "Scan stopped" : "AI scan complete"}
        </h2>
        <dl>
          <Fact name="Photo quality" value={`${score} of 100`} />
          <Fact name="Lines of text" value={found.text_lines} />
          <Fact name="QR code" value={found.qr.found ? (found.qr.batch ?? "Decoded") : "None found"} />
          <Fact name="Gemini" value={GEMINI[found.opinion.status]} />
        </dl>
        {unusable && <p>{found.explanation}</p>}
        {issues.length > 0 && (
          <ul className="tips">
            {issues.map((issue) => (
              <li key={issue.code}>
                {!unusable && `${issue.message} `}
                {issue.tip}
              </li>
            ))}
          </ul>
        )}
      </section>

      {!unusable && (
        <div className="details">
          {LAYOUT.map((name) => (
            <Detail
              key={name}
              name={name}
              read={found.fields[name]}
              value={values[name]}
              disabled={check.busy}
              onChange={(value) => setValues({ ...values, [name]: value })}
              onPoint={onPoint}
            />
          ))}
        </div>
      )}

      <ErrorNote error={check.error} />
      {unusable && children}
      <div className="actions">
        <button type="submit" className={unusable ? "quiet" : "main-action big"} disabled={check.busy}>
          {check.busy ? "Verifying…" : unusable ? "Verify anyway" : "Start Verification"}
        </button>
        {unusable && (
          <p className="aside">The answer will be “Unable to verify”. You can then ask for a review.</p>
        )}
      </div>
      <p role="status" className={READING_AGAIN.includes(check.step) && check.busy ? "aside" : "visually-hidden"}>
        {check.busy && (READING_AGAIN.includes(check.step) ? "Reading the photo once more…" : "Verifying…")}
      </p>
      {!unusable && children}
    </form>
  );
}

function Fact({ name, value }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function Detail({ name, read, value, disabled, onChange, onPoint }) {
  const id = useId();
  const original = read?.value ?? "";
  const changed = value.trim() !== original;
  const hint = changed ? null : describe(name, read);
  const point = read ? () => onPoint(name) : undefined;
  return (
    <div
      className="field detail"
      data-field={name}
      data-state={changed ? "changed" : read ? "read" : "missing"}
      onPointerEnter={point}
      onPointerLeave={() => onPoint(null)}
    >
      <label htmlFor={id}>{FIELDS[name]}</label>
      <input
        id={id}
        className={["batch_number", "manufacturing_date", "expiry_date"].includes(name) ? "print" : undefined}
        value={value}
        disabled={disabled}
        maxLength={name.endsWith("_date") ? 30 : name === "batch_number" ? 100 : 150}
        autoComplete="off"
        autoCapitalize={name === "batch_number" ? "characters" : undefined}
        spellCheck={false}
        aria-describedby={hint || changed ? `${id}-hint` : undefined}
        onFocus={point}
        onBlur={() => onPoint(null)}
        onChange={(event) => onChange(event.target.value)}
      />
      {hint && (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      )}
      {changed && (
        <p id={`${id}-hint`} className="hint">
          {read ? (
            <>
              Changed by you. The photo says{" "}
              <button type="button" className="link" disabled={disabled} onClick={() => onChange(original)}>
                {original}
              </button>
            </>
          ) : (
            "Typed in by you."
          )}
        </p>
      )}
    </div>
  );
}

function describe(name, read) {
  if (!read) {
    return EXAMPLES[name] ? `Not found. Type it as printed, such as ${EXAMPLES[name]}.` : "Not found in the photo.";
  }
  if (read.source === "qr") return "From the QR code.";
  if (read.source === "ai") return "Read by Gemini. Compare it with the photo.";
  if (read.confidence < CLEAR) return "Hard to read. Compare it with the photo.";
  // Names and strengths hardly ever have a label in front of them, so for those that says nothing.
  if (!read.labelled && !["medicine_name", "composition"].includes(name)) return "A guess: the package does not label it.";
  return null;
}
