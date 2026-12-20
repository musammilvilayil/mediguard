// Photos that are on their way from one page to the next. Kept in memory only.

let chosen = null; // picked on the start page, checked on the next one
let checked = null; // { check, photo: { url, width, height } }, shown at once on the result page

export function keepChosen(file) {
  chosen = file;
}

/** The photo picked on another page. It is handed over once. */
export function takeChosen() {
  const file = chosen;
  chosen = null;
  return file;
}

export async function keepChecked(check, file) {
  forgetRecent();
  const photo = await openPhoto(file).catch(() => null);
  checked = { check, photo };
}

export const recentCheck = (id) => (checked?.check.verification_id === Number(id) ? checked : null);

export function forgetRecent() {
  if (checked?.photo) URL.revokeObjectURL(checked.photo.url);
  checked = null;
  chosen = null;
}

/** A picture ready to be shown, with its size. Whoever opens one revokes its address. */
export async function openPhoto(blob) {
  const url = URL.createObjectURL(blob);
  const image = new Image();
  image.src = url;
  try {
    await image.decode();
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
  return { url, width: image.naturalWidth, height: image.naturalHeight };
}
