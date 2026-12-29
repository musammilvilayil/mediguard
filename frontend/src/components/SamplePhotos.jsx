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

const COMMONS = "https://commons.wikimedia.org/wiki/File:";
const LICENSES = "https://creativecommons.org/licenses/";
// name, label, file on Wikimedia Commons, author, license
const REAL = [
  ["cetcip-strip", "Stamp on gold foil, matches its test record", "Cetirizine10.JPG", "Kristoferb", "by-sa/3.0"],
  ["chlordiazepoxide-tub", "Print on its side, matches its test record", "Chlordiazepoxidetabletsgeneric.JPG", "not named, uploaded by Doc James", "by-sa/4.0"],
  ["oxycodon-blister", "German print, test record has another date", "GT-Oxycodon-Sicherheitsblister.jpg", "GeoTrinity", "by-sa/4.0"],
  ["iverheal-strip", "Clear stamp, matches its test record", "Ivermectin_tablets_(51710692835)_(cropped).jpg", "Bundesministerium für Finanzen", "by/2.0"],
  ["neorelax-strip", "Hard stamp, read wrongly", "Thiocolchicoside-Aceclofenac-Paracetamol_Tablet_-_Howrah_20170920111151.jpg", "Biswarup Ganguly", "by/3.0"],
  ["welset-strip", "Torn strip", "Paracetamol_650.jpg", "Dineshkumar Nallaveerappan", "by-sa/4.0"],
  ["amoxicillin-box", "Only the front of the box", "Amoxicillin.JPG", "Smile a While", "by/3.0"],
  ["lopex-box", "Box and blister from above", "Lopex.jpg", "Styroks", "by-sa/4.0"],
];

/** Made-up and real packages, for people who have none at hand. */
export default function SamplePhotos({ onChoose }) {
  const [failed, setFailed] = useState(false);

  async function choose(name) {
    setFailed(false);
    try {
      const response = await fetch(`/samples/${name}.jpg`);
      if (!response.ok) throw new Error("missing");
      onChoose(new File([await response.blob()], `${name.split("/").pop()}.jpg`, { type: "image/jpeg" }));
    } catch {
      setFailed(true);
    }
  }

  const photos = (list, folder) => (
    <div>
      {list.map(([name, label]) => (
        <button key={name} type="button" onClick={() => choose(folder + name)}>
          <img src={`/samples/${folder}${name}-small.jpg`} alt="" width="400" height="240" loading="lazy" />
          <span>{label}</span>
        </button>
      ))}
    </div>
  );

  return (
    <section className="samples">
      <h2>No package at hand? Try a sample</h2>
      {photos(SAMPLES, "")}
      <h3>Photos of real packages</h3>
      <p>
        These test how well the app reads real print. The records behind them are made for this test, so an answer says
        nothing about the real product.
      </p>
      {photos(REAL, "real/")}
      <details>
        <summary>Who took the photos of real packages</summary>
        <ul>
          {REAL.map(([name, , file, author, license]) => (
            <li key={name}>
              <a href={COMMONS + file}>{file.replaceAll("_", " ")}</a>, author: {author},{" "}
              <a href={LICENSES + license}>CC {license.toUpperCase().replace("/", " ")}</a>, made smaller or cropped
            </li>
          ))}
        </ul>
      </details>
      {failed && (
        <p className="field-error" role="alert">
          The sample photo could not be loaded. Try again.
        </p>
      )}
    </section>
  );
}
