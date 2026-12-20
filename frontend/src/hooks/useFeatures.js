import { useEffect, useState } from "react";

import { getFeatures } from "../services/api.js";

const NOTHING = { gemini: false, demo_accounts: [], anonymous_hours: 24 };

/** The optional parts of this installation, such as demo accounts and Gemini. */
export function useFeatures() {
  const [features, setFeatures] = useState(NOTHING);
  useEffect(() => {
    let shown = true;
    getFeatures().then((found) => shown && setFeatures(found));
    return () => {
      shown = false;
    };
  }, []);
  return features;
}
