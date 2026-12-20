import { usePhoto } from "../hooks/usePhoto.js";

/** A small preview for lists. It says nothing that the text beside it does not say. */
export default function PhotoThumb({ id }) {
  const { photo } = usePhoto(id, true);
  return <span className="thumb">{photo && <img src={photo.url} alt="" />}</span>;
}
