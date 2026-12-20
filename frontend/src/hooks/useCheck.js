import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router";

import { checkPackage, getProgress } from "../services/api.js";
import { keepChecked } from "../services/recent.js";
import { useSubmit } from "./useSubmit.js";

const ORDER = ["sending", "waiting", "quality", "detection", "ocr", "cnn", "matching"];
const ASK_EVERY = 400;

/** Sends a photo, follows the real steps on the server, and opens the result. */
export function useCheck() {
  const [step, setStep] = useState("sending");
  const navigate = useNavigate();
  const { submit, ...state } = useSubmit(
    useCallback(
      async (file) => {
        setStep("sending");
        const key = randomKey();
        const follow = setInterval(async () => {
          const reached = await getProgress(key).catch(() => null);
          if (reached) setStep((now) => (ORDER.indexOf(reached) > ORDER.indexOf(now) ? reached : now));
        }, ASK_EVERY);
        try {
          const check = await checkPackage(file, key);
          await keepChecked(check, file);
          navigate(`/checks/${check.verification_id}`);
        } finally {
          clearInterval(follow);
        }
      },
      [navigate],
    ),
  );

  // Leaving now would lose sight of a check that is still running.
  useEffect(() => {
    if (!state.busy) return undefined;
    const ask = (event) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [state.busy]);

  return { ...state, step, start: submit };
}

// crypto.randomUUID is missing when the site is opened over plain http, as on a home network.
const randomKey = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
