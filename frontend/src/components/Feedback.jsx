export function Loading({ children = "Loading…" }) {
  return (
    <p className="loading" role="status">
      <span className="spinner" aria-hidden="true" />
      {children}
    </p>
  );
}

export function ErrorNote({ error, onRetry, retryLabel = "Try again" }) {
  if (!error) return null;
  return (
    <div className="note note-error" role="alert">
      <p>{error.message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry}>
          {retryLabel}
        </button>
      )}
    </div>
  );
}

/** Shows the right state of a useRequest result, then the data. */
export function Loaded({ request, children }) {
  if (request.error) return <ErrorNote error={request.error} onRetry={request.reload} />;
  if (!request.data) return <Loading />;
  return (
    <div className="loaded" aria-busy={request.loading}>
      {children(request.data)}
    </div>
  );
}
