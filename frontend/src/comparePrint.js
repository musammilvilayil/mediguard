import { formatDay, isDay } from "./text.js";

// Puts a recorded value next to the print so that they can be compared character by character.

// Compared character by character. Names and strengths are written in many ways.
const CODES = ["batch_number", "manufacturing_date", "expiry_date"];
const MONTHS = [
  "JANUARY", "FEBRUARY", "MARCH", "APRIL", "MAY", "JUNE",
  "JULY", "AUGUST", "SEPTEMBER", "OCTOBER", "NOVEMBER", "DECEMBER",
]; // prettier-ignore

/** A recorded date written the way the package writes it: ("02/2030", "2028-02-29") is "02/2028". */
export function likePrint(print, recorded) {
  const [year, month, day] = recorded.split("-");
  const groups = print.match(/\d+|[A-Za-z]+/g) ?? [];
  const numbers = groups.filter((group) => /^\d/.test(group));
  const yearFirst = numbers[0]?.length === 4;
  const hasMonthName = numbers.length < groups.length;
  let order;
  if (hasMonthName) order = numbers.length === 2 ? [day, year] : [year];
  else if (numbers.length === 3) order = yearFirst ? [year, month, day] : [day, month, year];
  else order = yearFirst ? [year, month] : [month, year];
  if (order.length !== numbers.length) return null;

  let next = 0;
  return print.replace(/\d+|[A-Za-z]+/g, (group) => {
    if (/^\d/.test(group)) {
      const value = order[next++];
      return group.length === 1 ? String(Number(value)) : value.slice(-Math.max(2, group.length));
    }
    const name = MONTHS[Number(month) - 1];
    const same = group.length <= 4 ? name.slice(0, group.length) : name;
    return group === group.toUpperCase() ? same : same[0] + same.slice(1).toLowerCase();
  });
}

/** Splits `text` into parts that are the same as in `other` and parts that differ. */
export function differences(text, other) {
  if (text.length !== other.length) return [{ text, differs: true }];
  const parts = [];
  [...text].forEach((character, index) => {
    const differs = character.toUpperCase() !== other[index].toUpperCase();
    const last = parts.at(-1);
    if (last?.differs === differs) last.text += character;
    else parts.push({ text: character, differs });
  });
  return parts;
}

const plain = (text) => [{ text, differs: false }];

/** [print, record] of a compared field, each as parts, or null when there is nothing to show. */
export function comparePair({ field, status, read, reference }) {
  const record = isDay(reference) ? ((read && likePrint(read, reference)) ?? formatDay(reference)) : reference;
  if (!read || !record) return [read && plain(read), record && plain(record)];
  const marked = ["conflicting", "partial"].includes(status) && CODES.includes(field) && read !== record;
  return marked ? [differences(read, record), differences(record, read)] : [plain(read), plain(record)];
}
