import { comparePair } from "../comparePrint.js";
import { closeUp } from "../photoMath.js";
import { FIELDS, MATCHES } from "../text.js";
import { ToneIcon } from "./ResultMark.jsx";

/** Each printed detail above its record, with the differing characters marked. */
export default function Comparison({ fields, photo, onPoint }) {
  return (
    <ul className="comparison">
      {fields.map((field) => {
        const { label, tone } = MATCHES[field.status];
        return (
          <li
            key={field.field}
            data-tone={tone}
            onPointerEnter={() => onPoint?.(field.field)}
            onPointerLeave={() => onPoint?.(null)}
          >
            <h3>{FIELDS[field.field]}</h3>
            <p className="result-mark">
              <ToneIcon tone={tone} />
              {label}
            </p>
            <Pair field={field} />
            {photo && field.area.length === 4 && (
              <div className="close-up">
                <span role="img" aria-label="This detail in your photo" style={closeUp(field.area, photo)} />
              </div>
            )}
            <p className="aside">{field.note}</p>
          </li>
        );
      })}
    </ul>
  );
}

export function Pair({ field }) {
  const [print, record] = comparePair(field);
  return (
    <dl className={field.field === "medicine_name" ? "pair" : "pair print"}>
      <div>
        <dt>Package</dt>
        <dd>{print ? <Parts parts={print} /> : <span className="none">Not read</span>}</dd>
      </div>
      <div>
        <dt>Record</dt>
        <dd>{record ? <Parts parts={record} /> : <span className="none">No record</span>}</dd>
      </div>
    </dl>
  );
}

function Parts({ parts }) {
  return parts.map(({ text, differs }, index) => (differs ? <mark key={index}>{text}</mark> : text));
}
