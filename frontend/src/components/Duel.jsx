import { useRef, useState } from "react";
import { Link } from "react-router";

import { DETAILS, ROUNDS } from "../utils/packs.js";
import PackBox from "./PackBox.jsx";

/** The opening of the first page: a package, its record, and one detail that differs. */
export default function Duel() {
  const [round, setRound] = useState(0);
  const [pointed, setPointed] = useState(null);
  const [tried, setTried] = useState(null);
  const stage = useRef(null);
  const { record, changed, to } = ROUNDS[round];
  const box = { ...record, [changed]: to };
  const found = tried === changed;
  const last = round === ROUNDS.length - 1;

  const spotOf = (event) => event.target.closest?.("[data-spot]")?.dataset.spot ?? null;

  // Both boxes turn together, so that the same side of each can be seen.
  function turn(event) {
    if (event.pointerType !== "mouse" || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const x = event.clientX / window.innerWidth - 0.5;
    const y = event.clientY / window.innerHeight - 0.5;
    stage.current.style.setProperty("--turn", `${22 - x * 30}deg`);
    stage.current.style.setProperty("--tilt", `${-11 + y * 12}deg`);
  }

  function next() {
    if (found) setRound(last ? 0 : round + 1);
    setTried(found ? null : changed);
    setPointed(null);
  }

  return (
    <section
      ref={stage}
      className="duel"
      data-found={found || undefined}
      onPointerMove={turn}
      onPointerOver={(event) => setPointed(found ? null : spotOf(event))}
      onFocus={(event) => setPointed(found ? null : spotOf(event))}
      onClick={(event) => !found && spotOf(event) && setTried(spotOf(event))}
    >
      <span className="ground" data-side="package" />
      <span className="ground" data-side="record" />
      <h1>Spot the difference</h1>
      <p className="duel-task">
        <span role="status">
          {found ? (
            <>
              <strong>{last ? "That was the last one." : "Found it."}</strong> The package says{" "}
              <span className="print">{to}</span>, the record says <span className="print">{record[changed]}</span>.
            </>
          ) : tried ? (
            `The ${DETAILS[tried]} is the same on both. Look again.`
          ) : (
            "One detail on the package differs from its record. Can you find it?"
          )}
        </span>{" "}
        <button type="button" className="link" onClick={next}>
          {!found ? "Show me" : last ? "Start again" : "Try the next box"}
        </button>
      </p>
      <PackBox
        key={`package-${round}`}
        side="package"
        label="The package. Choose the detail that differs from the record."
        box={box}
        other={record}
        marked={found ? [changed] : []}
        pointed={pointed}
        buttons
      />
      <PackBox
        key={`record-${round}`}
        side="record"
        box={record}
        other={box}
        marked={found ? [changed] : []}
        pointed={pointed}
      />
      <p className="duel-offer lead">
        <strong>The package.</strong> Take a photo of yours.
      </p>
      <div className="duel-offer">
        <p className="lead">
          <strong>The record.</strong> MediGuard shows where the two differ.
        </p>
        <Link to="/check" className="button main-action big">
          Verify a medicine
        </Link>
      </div>
    </section>
  );
}
