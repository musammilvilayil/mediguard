import { useState } from "react";

import { useRequest } from "../hooks/useRequest.js";
import { useSearch } from "../hooks/useSearch.js";
import { useSubmit } from "../hooks/useSubmit.js";
import { getMedicines, getRecords } from "../services/api.js";
import { ErrorNote } from "./Feedback.jsx";
import FormField from "./FormField.jsx";

const NUMBERS = ["medicine", "source"];

/**
 * A form for one record. Empty optional fields are saved as "not recorded".
 *
 * A field is a text field, unless it has `options` ([[value, label], …]), `as="textarea"`,
 * `tick` (yes or no), `parts` (ingredients with their strengths) or `pick`: "medicine" or
 * "source" chooses another record.
 */
export default function RecordForm({ fields, start = {}, save, saveLabel, onSaved, onCancel }) {
  const [form, setForm] = useState(() =>
    Object.fromEntries(fields.map(({ name, tick, parts }) => [name, start[name] ?? (tick ? false : parts ? [] : "")])),
  );
  const { submit, busy, error } = useSubmit(save);

  const value = ({ name, pick, tick, parts }) => {
    if (tick) return form[name];
    if (parts) {
      const named = form[name].filter((part) => part.name.trim());
      return named.length ? named.map((part) => ({ name: part.name, strength: part.strength?.trim() || null })) : null;
    }
    if (NUMBERS.includes(pick)) return form[name] === "" ? null : Number(form[name]);
    return String(form[name]).trim() || null;
  };

  return (
    <form
      className="record-form"
      onSubmit={async (event) => {
        event.preventDefault();
        const saved = await submit(Object.fromEntries(fields.map((field) => [field.name, value(field)])));
        if (saved) onSaved(saved);
      }}
    >
      {fields.map((field, index) => (
        <Field
          key={field.name}
          field={field}
          autoFocus={index === 0}
          start={start}
          value={form[field.name]}
          error={error?.fields[field.name]}
          onChange={(next) => setForm((now) => ({ ...now, [field.name]: next }))}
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

function Field({ field, start, value, onChange, ...rest }) {
  const { name, options, pick, tick, parts, ...props } = field;
  const typed = { ...props, ...rest, value, onChange: (event) => onChange(event.target.value) };
  if (tick) {
    return (
      <label className="tick">
        <input type="checkbox" checked={value} onChange={(event) => onChange(event.target.checked)} />
        {props.label}
      </label>
    );
  }
  if (parts) return <Ingredients label={props.label} hint={props.hint} value={value} onChange={onChange} />;
  if (pick === "medicine") return <MedicinePicker {...typed} known={start.medicine_name ?? start.subject} />;
  if (pick === "source") return <SourcePicker {...typed} />;
  if (options) {
    return (
      <FormField {...typed} as="select">
        {!props.required && <option value="">Not recorded</option>}
        {options.map(([option, label]) => (
          <option key={option} value={option}>
            {label}
          </option>
        ))}
      </FormField>
    );
  }
  return <FormField {...typed} />;
}

/** Type a part of the name, then choose. Many medicines have the same name, so the maker is shown. */
function MedicinePicker({ label, value, known, onChange, ...props }) {
  const { query, field } = useSearch("");
  const found = useRequest(
    (signal) => (query ? getMedicines({ q: query, limit: 30 }, signal) : Promise.resolve({ total: 0, items: [] })),
    [query],
  );
  const items = found.data?.items ?? [];
  const chosen = items.some((item) => String(item.medicine_id) === String(value));
  return (
    <div className="picker">
      <FormField label={`Find: ${label.toLowerCase()}`} type="search" maxLength={100} {...field} />
      <FormField {...props} label={label} as="select" value={value} onChange={onChange}>
        <option value="">{query && !found.loading && items.length === 0 ? "Nothing found" : "Choose…"}</option>
        {value !== "" && !chosen && <option value={value}>{known ?? `Medicine ${value}`}</option>}
        {items.map((item) => (
          <option key={item.medicine_id} value={item.medicine_id}>
            {[item.medicine_name, item.strength, item.manufacturer].filter(Boolean).join(", ")}
          </option>
        ))}
      </FormField>
    </div>
  );
}

export function SourcePicker(props) {
  const sources = useRequest((signal) => getRecords("sources", { limit: 100 }, signal), []);
  return (
    <FormField {...props} as="select">
      <option value="">{props.required ? "Choose…" : "Not recorded"}</option>
      {sources.data?.items.map((source) => (
        <option key={source.source_id} value={source.source_id}>
          {source.name}
        </option>
      ))}
    </FormField>
  );
}

function Ingredients({ label, hint, value, onChange }) {
  const rows = [...value, { name: "", strength: "" }];
  const change = (index, name, text) => {
    const next = rows.map((row, at) => (at === index ? { ...row, [name]: text } : row));
    // The empty last row is only there to type in.
    onChange(next.filter((row, at) => at < next.length - 1 || row.name || row.strength));
  };
  return (
    <fieldset className="ingredient-rows">
      <legend>{label}</legend>
      {hint && <p className="hint">{hint}</p>}
      {rows.map((row, index) => (
        <div key={index}>
          <input
            aria-label={`Ingredient ${index + 1}`}
            placeholder="Name"
            maxLength={150}
            value={row.name}
            onChange={(event) => change(index, "name", event.target.value)}
          />
          <input
            aria-label={`Strength of ingredient ${index + 1}`}
            placeholder="Strength, such as 500 mg"
            maxLength={50}
            value={row.strength ?? ""}
            onChange={(event) => change(index, "strength", event.target.value)}
          />
        </div>
      ))}
    </fieldset>
  );
}
