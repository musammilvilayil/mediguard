// Boxes of made-up medicines. The values are those of the sample records in the database.

export const SAMPLOMOL = {
  art: "sun",
  colours: ["#1f47b8", "#f2542d"],
  name: "Samplomol 500",
  what: "Paracetamol Tablets IP 500 mg",
  batch: "SMP2401A",
  made: "03/2025",
  expires: "02/2028",
  pack: "10 × 15 tablets",
  maker: "SAMPLE Northfield Labs",
};

/** One detail of each package was changed. With these details the app calls every one of them suspicious. */
export const ROUNDS = [
  { record: SAMPLOMOL, changed: "expires", to: "02/2030" },
  {
    record: {
      art: "rings",
      colours: ["#a3222f", "#ffc75a"],
      name: "Testifen 400",
      what: "Ibuprofen Tablets IP 400 mg",
      batch: "TF40018",
      made: "11/2025",
      expires: "10/2028",
      pack: "10 × 15 tablets",
      maker: "SAMPLE Riverbend Pharma",
    },
    changed: "made",
    to: "11/2023",
  },
  {
    record: {
      art: "slope",
      colours: ["#146254", "#f4be3c"],
      name: "Demoxil 500",
      what: "Amoxicillin Capsules IP 500 mg",
      batch: "DMX5021",
      made: "08/2025",
      expires: "07/2027",
      pack: "10 × 10 capsules",
      maker: "SAMPLE Northfield Labs",
    },
    changed: "name",
    to: "Demoxyl 500",
  },
];

/** What each detail is called in a sentence. */
export const DETAILS = {
  name: "name",
  what: "strength",
  batch: "batch number",
  made: "manufacturing date",
  expires: "expiry date",
  pack: "pack size",
  maker: "manufacturer",
};
