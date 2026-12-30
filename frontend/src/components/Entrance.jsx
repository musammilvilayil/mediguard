import { SAMPLOMOL } from "../utils/packs.js";
import PackBox from "./PackBox.jsx";

/** The frame of the sign-in pages: the form, and on wide screens a box of medicine. */
export default function Entrance({ title, intro, children }) {
  return (
    <div className="page">
      <title>{`${title} · MediGuard`}</title>
      <div className="entrance">
        <div className="entrance-form">
          <header>
            <h1>{title}</h1>
            {intro && <p className="lead">{intro}</p>}
          </header>
          {children}
        </div>
        <PackBox box={SAMPLOMOL} label="A sample medicine box" />
      </div>
    </div>
  );
}
