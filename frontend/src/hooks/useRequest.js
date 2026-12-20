import { useCallback, useEffect, useState } from "react";

import { describeError } from "../services/api.js";

/**
 * Loads data for a screen. `load` gets an AbortSignal and runs again when `deps` change.
 * While it reloads, the earlier data stays, so lists do not flash.
 */
export function useRequest(load, deps) {
  const [state, setState] = useState({ loading: true, data: null, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    load(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ loading: false, data, error: null });
      })
      .catch(async (error) => {
        if (controller.signal.aborted) return;
        const described = await describeError(error);
        setState({ loading: false, data: null, error: described });
      });
    return () => controller.abort();
  }, [...deps, attempt]);

  const reload = useCallback(() => setAttempt((number) => number + 1), []);
  return { ...state, reload };
}
