import { DEMOS } from "../utils/demos.js";
import { closeUp } from "../utils/photoMath.js";
import { Pair } from "./Comparison.jsx";
import ResultMark from "./ResultMark.jsx";

const { photo, fields } = DEMOS[0];
const WIDE = { url: `/samples/${photo}-wide.webp`, width: 2400, height: 1100 };
const expiry = fields.find(({ field }) => field === "expiry_date");

/** One expiry date on its way from the box to the answer. */
export default function FourSteps() {
  return (
    <ol className="four-steps">
      <Step title="Take a photo" text="Or choose one from your phone or computer. No account is needed.">
        <div className="step-photo">
          <img src={`/samples/${photo}-small.jpg`} alt="" width="400" height="240" loading="lazy" />
        </div>
      </Step>
      <Step title="The app reads it" text="The print, the dates and any QR code. It tells you when a photo is too poor.">
        <div className="step-print">
          <span style={closeUp(expiry.area, WIDE)} />
        </div>
      </Step>
      <Step title="You check the details" text="It is filled in for you. Correct anything that was read wrongly.">
        <div className="step-field">
          <span>Expiry date</span>
          <span className="print">{expiry.read}</span>
        </div>
      </Step>
      <Step title="You see what differs" text="Each detail stands beside its record, with a clear answer and what to do next.">
        <div className="step-pair">
          <Pair field={expiry} />
          <ResultMark status="SUSPICIOUS" />
        </div>
      </Step>
    </ol>
  );
}

function Step({ title, text, children }) {
  return (
    <li>
      <div className="step-view" aria-hidden="true">
        {children}
      </div>
      <h3>{title}</h3>
      <p>{text}</p>
    </li>
  );
}
