import { StillStrip } from "./Strip.jsx";

/** The frame of the sign-in pages: the form, and on wide screens a strip of tablets. */
export default function Entrance({ title, intro, children }) {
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
          <StillStrip />
        </div>
      </div>
    </div>
  );
}
