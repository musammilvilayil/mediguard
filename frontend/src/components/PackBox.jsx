import { differences } from "../utils/comparePrint.js";
import { DETAILS } from "../utils/packs.js";

const BEFORE = { batch: "B.No. ", made: "MFG.  ", expires: "EXP.  " };

/**
 * A medicine box in three dimensions. Every detail on its front is a spot that can be pointed at,
 * and with `buttons` also pressed. In the spots in `marked`, the characters that differ from
 * `other` are marked, or all of them when there is no other box.
 */
export default function PackBox({ box, side, other, marked = [], pointed, buttons = false, label }) {
  const Spot = buttons ? "button" : "span";
  const spots = Object.keys(DETAILS).map((name) => (
    <Spot
      key={name}
      type={buttons ? "button" : undefined}
      className="spot"
      data-spot={name}
      data-pointed={pointed === name || undefined}
      data-marked={marked.includes(name) || undefined}
    >
      {BEFORE[name]}
      {marked.includes(name) ? <Marked text={box[name]} other={other?.[name]} /> : box[name]}
    </Spot>
  ));
  return (
    <div
      className="pack"
      data-art={box.art}
      data-side={side}
      style={{ "--one": box.colours[0], "--two": box.colours[1] }}
      role={buttons ? "group" : label && "img"}
      aria-label={label}
    >
      <div className="pack-body">
        <span className="pack-shadow" />
        <span className="pack-face pack-top" aria-hidden="true">
          {box.name}
        </span>
        <span className="pack-face pack-end" aria-hidden="true">
          {box.name}
        </span>
        <div className="pack-face pack-front">
          <span className="pack-art" />
          {spots}
        </div>
      </div>
    </div>
  );
}

function Marked({ text, other }) {
  if (!other) return <mark>{text}</mark>;
  return differences(text, other).map(({ text: part, differs }, index) =>
    differs ? <mark key={index}>{part}</mark> : part,
  );
}
