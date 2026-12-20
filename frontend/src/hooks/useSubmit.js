import { useCallback, useRef, useState } from "react";

import { describeError } from "../services/api.js";

/** Runs one save at a time and keeps its error for the form to show. */
export function useSubmit(action) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const running = useRef(false);

  const submit = useCallback(
    async (...values) => {
      if (running.current) return undefined;
      running.current = true;
      setBusy(true);
      setError(null);
      try {
        return await action(...values);
      } catch (failure) {
        setError(await describeError(failure));
        return undefined;
      } finally {
        running.current = false;
        setBusy(false);
      }
    },
    [action],
  );
  return { submit, busy, error, clearError: () => setError(null) };
}
