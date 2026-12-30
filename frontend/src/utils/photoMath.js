// Where a detail is in a photo. An area is four corners, clockwise from the top left, as shares
// of the photo's width and height.

/** The corners as points of a 100 by 100 drawing, moved out a little so the print stays free. */
export function outline(area, outX = 0.015, outY = 0.04) {
  const [a, b, c, d] = area;
  const along = [(b[0] + c[0] - a[0] - d[0]) / 2, (b[1] + c[1] - a[1] - d[1]) / 2];
  const down = [(c[0] + d[0] - a[0] - b[0]) / 2, (c[1] + d[1] - a[1] - b[1]) / 2];
  const move = ([x, y], right, below) => [
    x + along[0] * outX * right + down[0] * outY * below,
    y + along[1] * outX * right + down[1] * outY * below,
  ];
  return [move(a, -1, -1), move(b, 1, -1), move(c, 1, 1), move(d, -1, 1)]
    .map(([x, y]) => `${(x * 100).toFixed(2)},${(y * 100).toFixed(2)}`)
    .join(" ");
}

/** Styles for a box that shows only one detail of a photo. */
export function closeUp(area, photo) {
  const xs = area.map(([x]) => x * photo.width);
  const ys = area.map(([, y]) => y * photo.height);
  const margin = 0.2 * (Math.max(...ys) - Math.min(...ys));
  const left = Math.max(0, Math.min(...xs) - margin);
  const top = Math.max(0, Math.min(...ys) - margin);
  const width = Math.min(photo.width, Math.max(...xs) + margin) - left;
  const height = Math.min(photo.height, Math.max(...ys) + margin) - top;
  const share = (start, size, whole) => (size >= whole ? 0 : (100 * start) / (whole - size));
  return {
    "--shape": width / height,
    backgroundImage: `url(${photo.url})`,
    backgroundSize: `${(100 * photo.width) / width}% ${(100 * photo.height) / height}%`,
    backgroundPosition: `${share(left, width, photo.width)}% ${share(top, height, photo.height)}%`,
  };
}
