import { useEffect, useState } from "react";

import { getPhoto } from "../services/api.js";
import { openPhoto, recentCheck } from "../services/recent.js";

/** Photos need the sign-in, so an ordinary <img src> cannot load them. No id: no photo. */
export function usePhoto(id, small = false) {
  const [state, setState] = useState(() => ({ photo: recentCheck(id)?.photo ?? null, missing: false }));

  useEffect(() => {
    if (id === null || recentCheck(id)?.photo) return undefined;
    const controller = new AbortController();
    let opened = null;
    getPhoto(id, small, controller.signal)
      .then(openPhoto)
      .then((photo) => {
        opened = photo;
        if (controller.signal.aborted) URL.revokeObjectURL(photo.url);
        else setState({ photo, missing: false });
      })
      .catch(() => {
        if (!controller.signal.aborted) setState({ photo: null, missing: true });
      });
    return () => {
      controller.abort();
      if (opened) URL.revokeObjectURL(opened.url);
    };
  }, [id, small]);

  return state;
}
