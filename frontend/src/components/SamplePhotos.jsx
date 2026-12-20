import { useState } from "react";

const SAMPLES = [
  ["matches-records", "Matches the records"],
  ["wrong-expiry-date", "Wrong expiry date"],
  ["wrong-batch", "Batch of another medicine"],
  ["misspelled-brand", "Misspelled brand"],
  ["expired", "Expired"],
  ["unknown-batch", "Batch not in the records"],
  ["other-batch-in-qr", "QR code says otherwise"],
  ["blurry", "Blurry photo"],
];

/** Made-up packages, for people who have none at hand. */
export default function SamplePhotos({ onChoose }) {
  const [failed, setFailed] = useState(false);

  async function choose(name) {
    setFailed(false);
    try {
      const response = await fetch(`/samples/${name}.jpg`);
      if (!response.ok) throw new Error("missing");
      onChoose(new File([await response.blob()], `${name}.jpg`, { type: "image/jpeg" }));
    } catch {
      setFailed(true);
    }
  }

  return (
    <section className="samples">
      <h2>No package at hand? Try a sample</h2>
      <div>
        {SAMPLES.map(([name, label]) => (
          <button key={name} type="button" onClick={() => choose(name)}>
            <img src={`/samples/${name}-small.jpg`} alt="" width="400" height="240" loading="lazy" />
            <span>{label}</span>
          </button>
        ))}
      </div>
      {failed && (
        <p className="field-error" role="alert">
          The sample photo could not be loaded. Try again.
        </p>
      )}
    </section>
  );
}
