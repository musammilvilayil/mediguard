// The medicines on the shelf of the first page. All are made up. `says` is what a check would find.
// A phone has room for the ones with `phone`.

export const SHELF = [
  { kind: "jar", name: "Tablets", tone: "genuine", says: "Fits the record" },
  { kind: "syrup", name: "Syrup", tone: "unable", says: "No record found", phone: true },
  { kind: "box", name: "Samplomol 500", tone: "genuine", says: "Fits the record", phone: true },
  { kind: "carton", name: "Testifen 400", tone: "suspicious", says: "Expiry date differs", phone: true },
  { kind: "strip", name: "Demoxil 500", tone: "genuine", says: "Fits the record" },
  { kind: "tube", name: "Cream", tone: "unable", says: "Photo too blurry" },
  { kind: "drops", name: "Eye drops", tone: "genuine", says: "Fits the record" },
];

/** Where the round ends. */
export const REST = SHELF.findIndex(({ tone }) => tone === "suspicious");
