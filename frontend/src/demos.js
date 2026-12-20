// What MediGuard returned for its own sample photos: the text it read, where it stood in the
// photo, and the comparison with the sample records.

const NAME = [[0.4803, 0.2726], [0.811, 0.2414], [0.8135, 0.3653], [0.4834, 0.3966]]; // prettier-ignore
const BATCH = [[0.8175, 0.4822], [0.9234, 0.4731], [0.9244, 0.5237], [0.8185, 0.5329]]; // prettier-ignore
const MADE = [[0.7667, 0.5553], [0.8508, 0.5474], [0.8518, 0.6013], [0.7677, 0.6092]]; // prettier-ignore
const EXPIRES = [[0.7639, 0.6281], [0.8453, 0.6207], [0.8463, 0.6724], [0.7649, 0.6799]]; // prettier-ignore

/** The box itself, so that the light passes over the box and not over the table. */
export const BOX = [[0.4658, 0.22], [0.93, 0.1818], [0.9442, 0.7164], [0.4758, 0.76]]; // prettier-ignore

const samplomol = (expiry) => [
  { field: "medicine_name", status: "exact", read: "Samplomol 500", reference: "Samplomol 500", area: NAME },
  { field: "batch_number", status: "exact", read: "SMP2401A", reference: "SMP2401A", area: BATCH },
  { field: "manufacturing_date", status: "exact", read: "03/2025", reference: "2025-03-01", area: MADE },
  { field: "expiry_date", reference: "2028-02-29", area: EXPIRES, ...expiry },
];

export const DEMOS = [
  {
    photo: "wrong-expiry-date",
    choice: "Wrong expiry date",
    status: "SUSPICIOUS",
    alt: "A sample medicine box. The print reads Samplomol 500, batch SMP2401A, expiry 02/2030.",
    fields: samplomol({ status: "conflicting", read: "02/2030" }),
  },
  {
    photo: "matches-records",
    choice: "Everything matches",
    status: "APPEARS_GENUINE",
    alt: "A sample medicine box. The print reads Samplomol 500, batch SMP2401A, expiry 02/2028.",
    fields: samplomol({ status: "exact", read: "02/2028" }),
  },
  {
    photo: "unknown-batch",
    choice: "Batch not in the records",
    status: "UNABLE_TO_VERIFY",
    alt: "A sample medicine box. The print reads Mockazole 20, batch MKZ7790, expiry 03/2028.",
    fields: [
      {
        field: "medicine_name",
        status: "exact",
        read: "Mockazole 20",
        reference: "Mockazole 20",
        area: [[0.4814, 0.2705], [0.7747, 0.2457], [0.7767, 0.361], [0.4834, 0.3858]], // prettier-ignore
      },
      { field: "batch_number", status: "unavailable", read: "MKZ7790", reference: null, area: BATCH },
      { field: "manufacturing_date", status: "unavailable", read: "04/2026", reference: null, area: MADE },
      { field: "expiry_date", status: "unavailable", read: "03/2028", reference: null, area: EXPIRES },
    ],
  },
];
