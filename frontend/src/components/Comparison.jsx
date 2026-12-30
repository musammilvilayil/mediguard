import { comparePair } from "../utils/comparePrint.js";
import { closeUp } from "../utils/photoMath.js";
import { FIELDS, MATCHES } from "../utils/text.js";
import { ToneIcon } from "./ResultMark.jsx";

const SOURCES = { photo: "Package", qr: "QR code", ai: "Gemini", typed: "Typed in" };
const WORDS = ["medicine_name", "composition", "manufacturer"];

/**
 * Each printed detail beside its record, with the differing characters marked. `edited` holds what
 * the photo said about the details that were changed by hand.
 */
export default function Comparison({ fields, photo, edited = {}, onPoint }) {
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
            <div>
              <h3>{FIELDS[field.field]}</h3>
              <p className="result-mark">
                <ToneIcon tone={tone} />
                {label}
              </p>
              <p className="aside">
                {field.note}
                {field.field in edited &&
                  (edited[field.field]
                    ? ` Changed by hand. The app had read “${edited[field.field]}”.`
                    : " Typed in by hand. The app had not read it.")}
              </p>
            </div>
            <Pair field={field}>
              {photo && field.area.length === 4 && (
                <div className="close-up">
                  <span role="img" aria-label="This detail in your photo" style={closeUp(field.area, photo)} />
                </div>
              )}
            </Pair>
          </li>
        );
      })}
    </ul>
  );
}

export function Pair({ field, children }) {
  const [print, record] = comparePair(field);
  return (
    <dl className={WORDS.includes(field.field) ? "pair" : "pair print"}>
      <div>
        <dt>{SOURCES[field.source] ?? SOURCES.photo}</dt>
        <dd>
          {print ? <Parts parts={print} /> : <span className="none">Not read</span>}
          {children}
        </dd>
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
