// A request for an expert review that was made before signing in. It waits in this tab.

const KEY = "mediguard.pending-review";

export const keepPending = (id, message) => sessionStorage.setItem(KEY, JSON.stringify({ id: String(id), message }));

/** The message of the waiting request for this check, or null if there is none. */
export function pendingFor(id) {
  try {
    const waiting = JSON.parse(sessionStorage.getItem(KEY));
    return waiting?.id === String(id) ? (waiting.message ?? "") : null;
  } catch {
    return null;
  }
}

export const forgetPending = () => sessionStorage.removeItem(KEY);
