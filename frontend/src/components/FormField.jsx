import { useId } from "react";

/** A label, a control, an optional hint and its error, linked for screen readers. */
export default function FormField({ label, hint, error, as: Control = "input", children, ...props }) {
  const id = useId();
  const notes = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {hint && (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      )}
      <Control id={id} aria-describedby={notes || undefined} aria-invalid={error ? true : undefined} {...props}>
        {children}
      </Control>
      {error && (
        <p id={`${id}-error`} className="field-error">
          {error}
        </p>
      )}
    </div>
  );
}
