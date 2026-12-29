import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { DEMOS } from "../demos.js";

// The middle of each blister in the picture, in percent.
const TABLETS = [
  { to: "/check", name: "Verify a package", at: [21.57, 23.35] },
  { to: "/scan", name: "Scan a code", at: [56.59, 23.35] },
  { to: "/medicines", name: "Look up a medicine", at: [21.57, 68.67] },
  { to: "/medicines/rare", name: "Rare diseases", at: [56.59, 68.67] },
];
const FALL = 420; // the tablet leaves the strip, then the page opens

/** A strip of four tablets. Pressing one opens a part of the app. */
export default function Strip() {
  const navigate = useNavigate();
  const [popped, setPopped] = useState(null);

  function press(event, to) {
    const elsewhere = event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0;
    if (elsewhere || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    event.preventDefault();
    if (popped) return;
    setPopped(to);
    setTimeout(() => navigate(to), FALL);
  }

  return (
    <nav className="strip" aria-label="What you can do here">
      <StripPicture />
      <ul>
        {TABLETS.map(({ to, name, at }, index) => (
          <li key={to} style={{ left: `${at[0]}%`, top: `${at[1]}%` }} data-popped={popped === to || undefined}>
            <Link to={to} onClick={(event) => press(event, to)}>
              <Blister number={index + 1} />
              <span>{name}</span>
            </Link>
          </li>
        ))}
      </ul>
      <Stamp />
    </nav>
  );
}

/** The same strip as a picture, for pages where it has nothing to open. */
export function StillStrip() {
  return (
    <div className="strip still" role="img" aria-label="A strip of tablets with a batch number and an expiry date">
      <StripPicture />
      <ul>
        {TABLETS.map(({ to, at }, index) => (
          <li key={to} style={{ left: `${at[0]}%`, top: `${at[1]}%` }}>
            <Blister number={index + 1} />
          </li>
        ))}
      </ul>
      <Stamp />
    </div>
  );
}

const StripPicture = () => (
  <img
    className="strip-foil"
    src="/strip/strip-1300.webp"
    srcSet="/strip/strip-720.webp 720w, /strip/strip-1300.webp 1300w"
    sizes="(max-width: 64rem) 100vw, 52rem"
    alt=""
    width="1300"
    height="1040"
    fetchPriority="high"
  />
);

const Blister = ({ number }) => (
  <>
    <img className="blister" src={`/strip/tablet-${number}.webp`} alt="" width="320" height="320" />
    <img className="loose" src="/strip/tablet.webp" alt="" width="300" height="300" />
  </>
);

/** What is stamped on a strip, and what the app reads. The values are those of a sample record. */
function Stamp() {
  const read = Object.fromEntries(DEMOS[1].fields.map(({ field, read }) => [field, read]));
  return (
    <div className="stamp" aria-hidden="true">
      <p>
        Samplomol <span>500</span>
      </p>
      <p>Sample, not a real medicine</p>
      <dl>
        <div>
          <dt>B.No.</dt>
          <dd>{read.batch_number}</dd>
        </div>
        <div>
          <dt>Mfd.</dt>
          <dd>{read.manufacturing_date}</dd>
        </div>
        <div>
          <dt>Exp.</dt>
          <dd>{read.expiry_date}</dd>
        </div>
      </dl>
    </div>
  );
}
