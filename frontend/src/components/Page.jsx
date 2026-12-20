/** The heading and browser tab title that every screen has. */
export default function Page({ title, heading = title, intro, actions, narrow = false, children }) {
  return (
    <div className={narrow ? "page page-narrow" : "page"}>
      <title>{`${title} · MediGuard`}</title>
      <header className="page-head">
        <div>
          <h1>{heading}</h1>
          {intro && <p className="lead">{intro}</p>}
        </div>
        {actions && <div className="actions">{actions}</div>}
      </header>
      {children}
    </div>
  );
}
