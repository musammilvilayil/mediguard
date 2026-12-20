import { usePhoto } from "../hooks/usePhoto.js";

/** A small preview for lists. It says nothing that the text beside it does not say. */
export default function PhotoThumb({ id, deleted = false }) {
  const { photo } = usePhoto(deleted ? null : id, true);
  return <span className="thumb">{photo && <img src={photo.url} alt="" />}</span>;
}
