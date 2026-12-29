// Reads QR and Data Matrix codes in the browser, with the same reader that the server uses.
// It is large, so it is only loaded when somebody starts the camera.
import { prepareZXingModule, readBarcodes } from "zxing-wasm/reader";
import wasm from "zxing-wasm/reader/zxing_reader.wasm?url";

// From this site and not from a public server.
prepareZXingModule({ overrides: { locateFile: (path, prefix) => (path.endsWith(".wasm") ? wasm : prefix + path) } });

const OPTIONS = { formats: ["QRCode", "DataMatrix"], maxNumberOfSymbols: 1, tryHarder: true };

/** The text of the code in a picture, or null. */
export async function readCode(imageData) {
  const [found] = await readBarcodes(imageData, OPTIONS);
  return found?.text || null;
}
