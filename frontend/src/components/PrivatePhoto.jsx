import { useEffect, useState } from "react";

import { getPhoto } from "../services/api.js";

/** Photos need the sign-in, so an ordinary <img src> cannot load them. */
export default function PrivatePhoto({ id }) {
  const [url, setUrl] = useState(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let created = null;
    getPhoto(id, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        created = URL.createObjectURL(blob);
        setUrl(created);
      })
      .catch(() => {
        if (!controller.signal.aborted) setMissing(true);
      });
    return () => {
      controller.abort();
      if (created) URL.revokeObjectURL(created);
    };
  }, [id]);

  if (missing) {
    return <p className="photo photo-empty">The photo is no longer stored, or could not be loaded.</p>;
  }
  if (!url) return <p className="photo photo-empty">Loading the photo…</p>;
  return (
    <a href={url} target="_blank" rel="noreferrer" className="photo">
      <img src={url} alt="The checked package. Opens at full size." />
    </a>
  );
}
