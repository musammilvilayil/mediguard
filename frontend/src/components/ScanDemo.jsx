import { useEffect, useState } from "react";

import { BOX, DEMOS } from "../demos.js";
import { FIELDS, RESULTS, TONES } from "../text.js";
import { Pair } from "./Comparison.jsx";
import MarkedPhoto from "./MarkedPhoto.jsx";
import { ToneIcon } from "./ResultMark.jsx";

const LIGHT = 1100; // the light passes over the box
const READ = 180; // then the four details are highlighted
const COMPARE = 420; // then each is compared
const FIELD_COUNT = 4;
// 0: the light. 1 to 4: details read. 5 to 8: details compared. 9: the result.
const LAST = 1 + 2 * FIELD_COUNT;

/** Replays a real check of a sample box: light, read, compare, result. Under five seconds. */
export default function ScanDemo({ children }) {
  const [shown, setShown] = useState(0);
  const [step, setStep] = useState(() => (still() ? LAST : 0));
  const demo = DEMOS[shown];

  useEffect(() => {
    if (step >= LAST) return undefined;
    const wait = step === 0 ? LIGHT : step < FIELD_COUNT + 1 ? READ : COMPARE;
    const timer = setTimeout(() => setStep(step + 1), wait);
    return () => clearTimeout(timer);
  }, [step, shown]);

  const stageOf = (index) => (step > FIELD_COUNT + index ? "compared" : step > index ? "read" : "waiting");

  return (
    <>
      <div className="band table-top">
        <div className="table-photo">
          <MarkedPhoto
            key={demo.photo}
            src={`/samples/${demo.photo}-wide.webp`}
            alt={demo.alt}
            fields={demo.fields}
            stage={(field) => stageOf(demo.fields.indexOf(field))}
            scanning={step === 0}
            clip={BOX}
          />
        </div>
        {children}
      </div>
      <div className="band demo-result">
        <div>
          <dl>
            {demo.fields.map((field, index) => (
              <div key={field.field} className="demo-detail" data-stage={stageOf(index)} data-tone={TONES[field.status]}>
                <dt>
                  {FIELDS[field.field]}
                  <ToneIcon tone={TONES[field.status]} />
                </dt>
                <dd>
                  <Pair field={field} />
                </dd>
              </div>
            ))}
          </dl>
          <p className="demo-verdict" data-shown={step >= LAST} data-tone={RESULTS[demo.status].tone}>
            <ToneIcon tone={RESULTS[demo.status].tone} />
            {RESULTS[demo.status].label}
          </p>
          <fieldset className="choice">
            <legend>Sample box</legend>
            {DEMOS.map(({ photo, choice }, index) => (
              <label key={photo}>
                <input
                  type="radio"
                  name="demo"
                  checked={index === shown}
                  onChange={() => {
                    setShown(index);
                    setStep(still() ? LAST : 0);
                  }}
                />
                {choice}
              </label>
            ))}
          </fieldset>
        </div>
      </div>
    </>
  );
}

const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
