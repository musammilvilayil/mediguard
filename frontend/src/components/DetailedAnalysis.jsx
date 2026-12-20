import { count } from "../text.js";

const DETECTORS = {
  custom: "Package detector trained for this project",
  generic: "General object detector (YOLOv8n), not trained on medicine packages",
  opencv: "Simple print detection, because no trained package detector found one",
};
const STEPS = {
  quality: "photo quality",
  detection: "finding the package",
  ocr: "reading the text",
  matching: "comparing with the records",
  cnn: "visual model",
};

/** For healthcare professionals and admins: what each part of the check saw. */
export default function DetailedAnalysis({ check }) {
  const { detection, ocr, cnn, timings_ms: timings } = check.analysis;
  return (
    <details className="analysis">
      <summary>Detailed analysis</summary>
      <dl>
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
            {check.quality.width} × {check.quality.height} pixels, sharpness {check.quality.sharpness.toFixed(2)},
            brightness {check.quality.brightness.toFixed(0)}, reflections{" "}
            {(check.quality.glare_ratio * 100).toFixed(1)}%
          </dd>
        </div>
        <div>
          <dt>Time taken</dt>
          <dd>
            {Object.entries(timings)
              .map(([step, ms]) => `${STEPS[step] ?? step} ${(ms / 1000).toFixed(2)} s`)
              .join(", ")}
          </dd>
        </div>
      </dl>
      {ocr?.lines.length > 0 && (
        <table className="ocr-lines">
          <caption>{count(ocr.lines.length, "line")} of text read from the photo</caption>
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
                <td>{line.text}</td>
                <td className="number">{line.confidence.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </details>
  );
}
