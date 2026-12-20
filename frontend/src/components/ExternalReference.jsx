import { useFeatures } from "../hooks/useFeatures.js";
import { useRequest } from "../hooks/useRequest.js";
import { getExternal } from "../services/api.js";
import { ErrorNote, Loading } from "./Feedback.jsx";

const REAL = {
  yes: "The name belongs to a known medicine.",
  no: "No known medicine with this name was found.",
  unclear: "It is not clear whether a medicine with this name exists.",
};

/** Background reading from the web. It is loaded after the result and never changes it. */
export default function ExternalReference({ check }) {
  const { gemini } = useFeatures();
  return (
    <section className="analysis external">
      <h2>External reference</h2>
      {gemini ? (
        <LookUp id={check.verification_id} />
      ) : (
        <p>Not configured. With a Gemini key, MediGuard can look up what is publicly known about a medicine name.</p>
      )}
    </section>
  );
}

function LookUp({ id }) {
  const request = useRequest((signal) => getExternal(id, signal), [id]);
  if (request.error) return <ErrorNote error={request.error} onRetry={request.reload} />;
  if (!request.data) return <Loading>Looking up the name…</Loading>;
  const found = request.data;
  if (found.status !== "done") {
    return (
      <p>
        {found.status === "failed"
          ? "The web lookup did not work. The result above does not depend on it."
          : "Nothing was found about this name."}
      </p>
    );
  }
  return (
    <>
      <p>
        <strong>{found.label}.</strong> {REAL[found.is_real_product]}
      </p>
      <dl className="facts">
        <div>
          <dt>Active ingredient</dt>
          <dd>{found.active_ingredient ?? "Not found"}</dd>
        </div>
        <div>
          <dt>Usual use</dt>
          <dd>{found.usual_use ?? "Not found"}</dd>
        </div>
        <div>
          <dt>Public recalls and warnings</dt>
          <dd>
            {found.alerts.length === 0 ? (
              "None found, which does not mean there are none"
            ) : (
              <ul className="tips">
                {found.alerts.map((alert) => (
                  <li key={alert}>{alert}</li>
                ))}
              </ul>
            )}
          </dd>
        </div>
      </dl>
      {(found.sources.length > 0 || found.searches.length > 0) && (
        <div>
          <h3>Sources</h3>
          <ul className="tips">
            {found.sources.map(({ title, url }) => (
              <li key={url}>
                <a href={url} target="_blank" rel="noreferrer">
                  {title}
                </a>
              </li>
            ))}
            {found.searches.map((search) => (
              <li key={search}>
                <a
                  href={`https://www.google.com/search?${new URLSearchParams({ q: search })}`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Google search: {search}
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}
