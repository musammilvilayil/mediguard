import { useCallback, useEffect, useState } from "react";

import { getHealth } from "../services/api.js";

const MESSAGES = {
  loading: "Checking the MediGuard service…",
  ok: "The MediGuard service and its database are running.",
  error: "The MediGuard service is not responding. Check that it is running, then try again.",
};

export default function SystemStatus() {
  const [state, setState] = useState("loading");

  const check = useCallback(async (signal) => {
    setState("loading");
    try {
      await getHealth(signal);
      setState("ok");
    } catch {
      if (!signal?.aborted) setState("error");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    check(controller.signal);
    return () => controller.abort();
  }, [check]);

  return (
    <div className="status" data-state={state}>
      <p role="status">{MESSAGES[state]}</p>
      {state === "error" && (
        <button type="button" onClick={() => check()}>
          Check again
        </button>
      )}
    </div>
  );
}
