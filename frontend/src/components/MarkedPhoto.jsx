import { outline } from "../utils/photoMath.js";
import { TONES } from "../utils/text.js";
import { ToneIcon } from "./ResultMark.jsx";

/**
 * A photo with its printed details marked. A field has an `area` and a `status`. `stage` is
 * "read" (highlighted) or "compared" (outlined by result), for all fields or per field.
 */
export default function MarkedPhoto({ src, alt, fields = [], stage = "compared", active, scanning, clip, children }) {
  const placed = fields.filter((field) => field.area?.length === 4);
  const stageOf = (field) => (typeof stage === "function" ? stage(field) : stage);
  return (
    <div className="marked-photo" data-active={active ? "" : undefined}>
      <img src={src} alt={alt} />
      {scanning && (
        <span className="scan" aria-hidden="true" style={clip && { clipPath: `polygon(${percent(clip)})` }}>
          <span />
        </span>
      )}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        {placed.map((field, index) => (
          <polygon
            key={field.field}
            points={outline(field.area)}
            data-stage={stageOf(field)}
            data-tone={TONES[field.status]}
            data-active={active === field.field ? "" : undefined}
            style={{ "--order": index }}
          />
        ))}
      </svg>
      {placed.map((field, index) => (
        <span
          key={field.field}
          className="photo-pin"
          data-stage={stageOf(field)}
          data-tone={TONES[field.status]}
          style={{ ...pinPlace(field.area), "--order": index }}
        >
          <ToneIcon tone={TONES[field.status]} />
        </span>
      ))}
      {children}
    </div>
  );
}

const percent = (area) => area.map(([x, y]) => `${x * 100}% ${y * 100}%`).join(", ");

/** On the right end of the print, where the label does not stand. */
const pinPlace = ([, b, c]) => ({
  insetInlineStart: `${(b[0] + c[0]) * 50}%`,
  insetBlockStart: `${(b[1] + c[1]) * 50}%`,
});
