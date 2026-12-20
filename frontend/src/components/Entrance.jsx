import { DEMOS } from "../demos.js";
import MarkedPhoto from "./MarkedPhoto.jsx";

/** The frame of the sign-in pages: the form, and on wide screens what the account is for. */
export default function Entrance({ title, intro, children }) {
  const [demo] = DEMOS;
  return (
    <div className="page">
      <title>{`${title} · MediGuard`}</title>
      <div className="entrance">
        <div>
          <div className="entrance-form">
            <header>
              <h1>{title}</h1>
              {intro && <p className="lead">{intro}</p>}
            </header>
            {children}
          </div>
          <MarkedPhoto src="/samples/wrong-expiry-date.jpg" alt={demo.alt} />
        </div>
      </div>
    </div>
  );
}
