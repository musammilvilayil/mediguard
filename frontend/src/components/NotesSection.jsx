import { useState } from "react";

import { useSubmit } from "../hooks/useSubmit.js";
import { saveNotes } from "../services/api.js";
import { formatMoment } from "../text.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

/** What staff know about a package. Other staff see it, the person who made the check does not. */
export default function NotesSection({ check, onSaved }) {
  const [writing, setWriting] = useState(false);
  const [text, setText] = useState(check.professional_notes ?? "");
  const { submit, busy, error } = useSubmit(saveNotes);

  async function save(event) {
    event.preventDefault();
    if (await submit(check.verification_id, text.trim() || null)) {
      setWriting(false);
      onSaved();
    }
  }

  return (
    <section className="report-section">
      <h2>Professional notes</h2>
      {check.professional_notes && !writing && (
        <article className="report">
          <p className="written">{check.professional_notes}</p>
          <p className="aside">
            {check.notes_by ?? "Somebody"}, {formatMoment(check.notes_at)}
          </p>
        </article>
      )}
      {writing ? (
        <form onSubmit={save}>
          <FormField
            label="Notes"
            hint="Pharmacists, healthcare professionals and admins can read this. Consumers cannot."
            as="textarea"
            rows={5}
            maxLength={2000}
            autoFocus
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <ErrorNote error={error} />
          <div className="actions">
            <button type="submit" disabled={busy}>
              {busy ? "Saving…" : "Save notes"}
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => {
                setText(check.professional_notes ?? "");
                setWriting(false);
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <>
          {!check.professional_notes && <p>Nobody has written down what they know about this package yet.</p>}
          <button type="button" className="quiet" onClick={() => setWriting(true)}>
            {check.professional_notes ? "Change the notes" : "Write notes"}
          </button>
        </>
      )}
    </section>
  );
}
