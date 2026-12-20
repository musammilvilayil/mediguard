import { count } from "../text.js";

const DETECTORS = {
  custom: "Package detector trained for this project",
  generic: "General object detector (YOLOv8n), not trained on medicine packages",
  opencv: "Found by its print, without a trained detector",
};
const STEPS = {
  prepare: "Open the photo",
  quality: "Photo quality",
  detection: "Find the package",
  ocr: "Read the print",
  cnn: "Visual model",
  matching: "Compare with records",
};

/** For healthcare professionals and admins: what each part of the check saw. */
export default function DetailedAnalysis({ check }) {
  const { detection, ocr, cnn, timings_ms: timings } = check.analysis;
  const steps = Object.entries(timings).filter(([step]) => STEPS[step]);
  const longest = Math.max(1, ...steps.map(([, ms]) => ms));
  return (
    <section className="analysis">
      <h2>Detailed analysis</h2>
      <div className="columns">
        <dl className="facts">
          <div>
            <dt>Package detection</dt>
            <dd>
              {detection ? DETECTORS[detection.method] : "Skipped, because the photo was not usable"}
              {detection?.confidence != null && `. Confidence ${detection.confidence.toFixed(2)}`}
            </dd>
          </div>
          <div>
            <dt>Visual model</dt>
            <dd>
              {cnn.available
                ? `${cnn.arch}, version ${cnn.version}. Score ${Number(check.cnn_score).toFixed(4)}`
                : "Not available. No trained weights are installed"}
            </dd>
          </div>
          <div>
            <dt>Photo</dt>
            <dd>
              {check.quality.width} × {check.quality.height} pixels, sharpness{" "}
              {check.quality.sharpness.toFixed(2)}, brightness {check.quality.brightness.toFixed(0)}, reflections{" "}
              {(check.quality.glare_ratio * 100).toFixed(1)}%
            </dd>
          </div>
        </dl>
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
        </div>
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
    </section>
  );
}
