import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router";

import { checkPackage, getProgress, readPackage } from "../services/api.js";
import { keepChecked } from "../services/recent.js";
import { useSubmit } from "./useSubmit.js";

const ORDER = ["sending", "waiting", "quality", "detection", "ocr", "cnn", "opinion", "matching"];
const ASK_EVERY = 400;

/** Reads a photo so that the form can be filled in. Nothing is saved yet. */
export function useReading() {
  const [read, setRead] = useState(null);
  const [step, follow] = useSteps();
  const { submit, ...state } = useSubmit(
    useCallback(
      async (file) => {
        setRead(null);
        const found = await follow((key) => readPackage(file, key));
        setRead({ file, found });
      },
      [follow],
    ),
  );
  return { ...state, step, start: submit, read };
}

/** Sends the photo with the details of the form, and opens the saved result. */
export function useCheck() {
  const [step, follow] = useSteps();
  const navigate = useNavigate();
  const { submit, ...state } = useSubmit(
    useCallback(
      async (file, fields) => {
        const check = await follow((key) => checkPackage(file, key, fields));
        await keepChecked(check, file);
        navigate(`/checks/${check.verification_id}`);
      },
      [follow, navigate],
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

/** [the step the server has reached, a function that runs a request and follows its steps] */
function useSteps() {
  const [step, setStep] = useState("sending");
  const follow = useCallback(async (request) => {
    setStep("sending");
    const key = randomKey();
    const asking = setInterval(async () => {
      const reached = await getProgress(key).catch(() => null);
      if (reached) setStep((now) => (ORDER.indexOf(reached) > ORDER.indexOf(now) ? reached : now));
    }, ASK_EVERY);
    try {
      return await request(key);
    } finally {
      clearInterval(asking);
    }
  }, []);
  return [step, follow];
}

// crypto.randomUUID is missing when the site is opened over plain http, as on a home network.
const randomKey = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, "0")).join("");
