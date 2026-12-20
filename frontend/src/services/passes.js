// A check made without an account can be opened again with its pass. Passes stay in this tab.

const KEY = "mediguard.passes";
const KEPT = 20;

function read() {
  try {
    return JSON.parse(sessionStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
}

export function keepPass(id, pass) {
  const entries = [...Object.entries(read()).filter(([other]) => other !== String(id)), [id, pass]];
  sessionStorage.setItem(KEY, JSON.stringify(Object.fromEntries(entries.slice(-KEPT))));
}

/** The header that opens this check, or nothing if it was made with an account. */
export function passFor(id) {
  const pass = read()[id];
  return pass ? { "X-Check-Pass": pass } : {};
}

export const forgetPasses = () => sessionStorage.removeItem(KEY);
