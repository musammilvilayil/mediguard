import { useState } from "react";

import { useSubmit } from "../hooks/useSubmit.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

/** A form for one record. Empty optional fields are saved as "not recorded". */
export default function RecordForm({ fields, start = {}, save, saveLabel, onSaved, onCancel }) {
  const [form, setForm] = useState(() => Object.fromEntries(fields.map(({ name }) => [name, start[name] ?? ""])));
  const { submit, busy, error } = useSubmit(save);
  return (
    <form
      className="record-form"
      onSubmit={async (event) => {
        event.preventDefault();
        const body = Object.fromEntries(Object.entries(form).map(([name, value]) => [name, value.trim() || null]));
        const saved = await submit(body);
        if (saved) onSaved(saved);
      }}
    >
      {fields.map(({ name, ...props }, index) => (
        <FormField
          key={name}
          {...props}
          autoFocus={index === 0}
          value={form[name]}
          error={error?.fields[name]}
          onChange={(event) => setForm({ ...form, [name]: event.target.value })}
        />
      ))}
      <div className="actions">
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : saveLabel}
        </button>
        <button type="button" className="quiet" onClick={onCancel}>
          Cancel
        </button>
      </div>
      <ErrorNote error={error} />
    </form>
  );
}
