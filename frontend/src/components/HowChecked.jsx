import { count } from "../utils/text.js";

const STEPS = {
  prepare: "Open the photo",
  quality: "Photo quality",
  detection: "Find the package",
  qr: "QR code",
  ocr: "Read the print",
  cnn: "Visual model",
  opinion: "Gemini",
  matching: "Compare with records",
};
const NO_OPINION = {
  not_configured: "Not configured.",
  skipped: "Not asked, because the photo could not be used.",
  failed: "Gemini did not answer in time. The result does not depend on it.",
};
const VERDICTS = {
  GENUINE: "No sign of a fake seen",
  SUSPICIOUS: "Something looks wrong",
  UNCERTAIN: "Not sure",
};

/** The photo, and everything that took part in the check, with its version. */
export default function HowChecked({ check }) {
  const { quality, qr, models } = check;
  return (
    <section className="analysis">
      <h2>How it was checked</h2>
      <div className="three">
        <div>
          <h3>The photo</h3>
          <dl className="facts">
            <Fact name="Quality">{quality.score === null ? "Not scored" : `${quality.score} of 100`}</Fact>
            <Fact name="Size">
              {quality.width} × {quality.height} pixels
            </Fact>
            <Fact name="Sharpness">{quality.sharpness.toFixed(0)}</Fact>
            <Fact name="Brightness">{quality.brightness.toFixed(0)} of 255</Fact>
            <Fact name="Contrast">{quality.contrast.toFixed(0)}</Fact>
            <Fact name="Reflections">{(quality.glare_ratio * 100).toFixed(1)}%</Fact>
            {quality.coverage !== null && (
              <Fact name="Share with the package">
                {quality.coverage < 0.01 ? "No outline found" : `${(quality.coverage * 100).toFixed(0)}%`}
              </Fact>
            )}
            <Fact name="QR code">{qr.payload ? <span className="print">{qr.payload}</span> : "None decoded"}</Fact>
          </dl>
        </div>
        <div>
          <h3>What took part</h3>
          <dl className="facts">
            {Object.entries(models).map(([name, version]) => (
              <Fact key={name} name={name}>
                {version}
              </Fact>
            ))}
          </dl>
          <p className="aside">
            {check.cnn_available
              ? `The visual model gave a score of ${Number(check.cnn_score).toFixed(2)} from 0 to 1. ${check.cnn_meaning}`
              : "Without a visual model, the look of the package was not checked. Only the print was used."}
          </p>
        </div>
        <Opinion opinion={check.opinion} visual={check.visual} />
      </div>
      {check.analysis && <Technical analysis={check.analysis} />}
    </section>
  );
}

function Opinion({ opinion, visual }) {
  return (
    <div>
      <h3>AI visual opinion</h3>
      {opinion.status === "done" ? (
        <>
          <p>
            <strong>{VERDICTS[opinion.verdict]}</strong>, {opinion.score} of 100, by Gemini
          </p>
          {opinion.issues.length > 0 && <Said title="It points out" items={opinion.issues} />}
          {opinion.evidence.length > 0 && <Said title="It finds normal" items={opinion.evidence} />}
          {visual.score !== null && (
            <p>
              Together with the visual model, the look of the package scores <strong>{visual.score} of 100</strong>.
              Gemini counts for {Math.round(visual.gemini_weight * 100)}%.
            </p>
          )}
          <p className="aside">This opinion never decides the result alone.</p>
        </>
      ) : (
        <p>{NO_OPINION[opinion.status]}</p>
      )}
    </div>
  );
}

function Said({ title, items }) {
  return (
    <div>
      <p>{title}:</p>
      <ul className="tips">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function Fact({ name, children }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}

/** For healthcare professionals and admins only: the server does not send it to others. */
function Technical({ analysis: { detection, ocr, timings_ms: timings } }) {
  const steps = Object.entries(timings).filter(([step]) => STEPS[step]);
  const longest = Math.max(1, ...steps.map(([, ms]) => ms));
  return (
    <div className="columns technical">
      <div className="timings">
        <h3>Time taken</h3>
        <ol className="bars">
          {steps.map(([step, ms]) => (
            <li key={step}>
              <span>{STEPS[step]}</span>
              <span className="number">{(ms / 1000).toFixed(2)} s</span>
              <span className="track">
                <span style={{ inlineSize: `${(100 * ms) / longest}%` }} />
              </span>
            </li>
          ))}
        </ol>
        {detection?.confidence != null && (
          <p className="aside">The package was found with a confidence of {detection.confidence.toFixed(2)}.</p>
        )}
      </div>
      {ocr?.lines.length > 0 && (
        <details>
          <summary>{count(ocr.lines.length, "line")} of text read from the photo</summary>
          <table className="ocr-lines">
            <thead>
              <tr>
                <th scope="col">Text</th>
                <th scope="col" className="number">
                  Confidence
                </th>
              </tr>
            </thead>
            <tbody>
              {ocr.lines.map((line, index) => (
                <tr key={index}>
                  <td className="print">{line.text}</td>
                  <td className="number">{line.confidence.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </div>
  );
}
