import { useEffect, useState } from "react";
import { Link } from "react-router";

import { REST, SHELF } from "../utils/shelf.js";
import { ToneIcon } from "./ResultMark.jsx";
import ShelfItem from "./ShelfItem.jsx";

const PAUSE = 1100;

/** The first screen: what MediGuard is for, and a shelf where one package after the other is checked. */
export default function Opening() {
  // The places that are still to visit. The first one is where the camera is now.
  const [round, setRound] = useState(() => (matches("(prefers-reduced-motion: reduce)") ? [REST] : wholeRound()));
  const chosen = round[0];

  useEffect(() => {
    if (round.length === 1) return undefined;
    const timer = setTimeout(() => setRound(round.slice(1)), PAUSE);
    return () => clearTimeout(timer);
  }, [round]);

  return (
    <section className="opening">
      <h1>
        Check the box <span>before you trust it</span>
      </h1>
      <div className="opening-offer">
        <p className="lead">
          Take one photo of a medicine package. MediGuard reads the name, batch number and dates, and compares them with
          the record.
        </p>
        <p className="actions">
          <Link to="/check" className="button main-action big">
            Verify a medicine
          </Link>
          <Link to="/medicines" className="button quiet big">
            Search and compare prices
          </Link>
        </p>
      </div>
      <ul className="shelf">
        {SHELF.map(({ kind, name, tone, says, phone }, index) => (
          <li key={kind} data-kind={kind} data-phone={phone}>
            <button type="button" aria-pressed={chosen === index} onClick={() => setRound([index])}>
              <span className="visually-hidden">{name}: </span>
              <span className="shelf-says">
                <ToneIcon tone={tone} />
                {says}
              </span>
              <ShelfItem kind={kind} />
            </button>
          </li>
        ))}
      </ul>
      <p className="shelf-edge">Choose a package to check it. These medicines are made up.</p>
    </section>
  );
}

const matches = (query) => window.matchMedia(query).matches;

function wholeRound() {
  const narrow = matches("(max-width: 48rem)"); // as in landing.css
  const places = SHELF.map((_, index) => index).filter((index) => !narrow || SHELF[index].phone);
  return [...places, REST];
}
