import { useCallback, useEffect, useState } from "react";

import { describeError } from "../services/api.js";

/**
 * Loads data for a screen. `load` gets an AbortSignal and runs again when `deps` change.
 * While it reloads, the earlier data stays, so lists do not flash. With `start`, the screen
 * already has its data and nothing is loaded until something changes.
 */
export function useRequest(load, deps, start = null) {
  const [state, setState] = useState({ loading: !start, data: start, error: null });
  const [attempt, setAttempt] = useState(0);
  const key = JSON.stringify([...deps, attempt]);
  const [loaded, setLoaded] = useState(start ? key : null);

  useEffect(() => {
    if (key === loaded) return undefined;
    const controller = new AbortController();
    setState((previous) => ({ ...previous, loading: true, error: null }));
    load(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        setState({ loading: false, data, error: null });
        setLoaded(key);
      })
      .catch(async (error) => {
        if (controller.signal.aborted) return;
        const described = await describeError(error);
        setState({ loading: false, data: null, error: described });
      });
    return () => controller.abort();
  }, [key, loaded]);

  const reload = useCallback(() => setAttempt((number) => number + 1), []);
  return { ...state, reload };
}
