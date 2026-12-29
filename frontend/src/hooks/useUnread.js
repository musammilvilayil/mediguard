import { useEffect, useState } from "react";

import { getNotifications } from "../services/api.js";

const ASK_EVERY = 60_000;

/** How many messages somebody has not opened yet. Asks again on every page and once a minute. */
export function useUnread(user, pathname) {
  const [unread, setUnread] = useState(0);
  const id = user?.user_id;
  useEffect(() => {
    if (!id) {
      setUnread(0);
      return undefined;
    }
    const controller = new AbortController();
    const ask = () =>
      getNotifications({ limit: 1 }, controller.signal)
        .then((found) => setUnread(found.unread))
        .catch(() => {});
    ask();
    const timer = setInterval(() => document.visibilityState === "visible" && ask(), ASK_EVERY);
    window.addEventListener("mediguard:read", ask);
    return () => {
      controller.abort();
      clearInterval(timer);
      window.removeEventListener("mediguard:read", ask);
    };
  }, [id, pathname]);
  return unread;
}
