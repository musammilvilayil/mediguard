import { Link } from "react-router";

import Duel from "../../components/Duel.jsx";
import FourSteps from "../../components/FourSteps.jsx";
import Opening from "../../components/Opening.jsx";
import ResultMark, { ToneIcon } from "../../components/ResultMark.jsx";
import SampleNotice from "../../components/SampleNotice.jsx";
import ScanDemo from "../../components/ScanDemo.jsx";

/** The first page for visitors. People with an account see their own start page instead. */
export default function LandingPage() {
  return (
    <div className="page landing">
      <title>MediGuard: verify a medicine package from a photo</title>
      <Opening />

      <ScanDemo>
        <h2>The app does it from a photo</h2>
        <p className="lead">
          It reads the print and puts each detail beside the record of that batch.
        </p>
      </ScanDemo>

      <section>
        <h2>From a photo to an answer in four steps</h2>
        <FourSteps />
      </section>

      <Duel />

      <section className="band answers-band">
        <h2>You get one of three answers</h2>
        <dl className="big-answers">
          <Answer tone="genuine" name="Appears genuine">
            The name, batch number and expiry date agree with a record. This is not proof.
          </Answer>
          <Answer tone="suspicious" name="Suspicious">
            Something printed on the package disagrees with its record. You can send it to a clinician.
          </Answer>
          <Answer tone="unable" name="Unable to verify">
            The photo could not be read, or there is no record. This says nothing bad about the medicine.
          </Answer>
        </dl>
      </section>

      <section className="photo-pair">
        <div>
          <h2>A blurry photo never gets a good result</h2>
          <p>
            Blur, darkness and reflections are tested first. If the print may be misread, you get tips for a
            better photo instead.
          </p>
        </div>
        <figure>
          <img src="/samples/blurry-small.jpg" alt="A sample box, blurred" width="400" height="240" loading="lazy" />
          <figcaption>
            <ResultMark status="UNABLE_TO_VERIFY" />
          </figcaption>
        </figure>
        <figure>
          <img
            src="/samples/matches-records-small.jpg"
            alt="The same box, sharp"
            width="400"
            height="240"
            loading="lazy"
          />
          <figcaption>
            <ResultMark status="APPEARS_GENUINE" />
          </figcaption>
        </figure>
      </section>

      <nav className="places" aria-label="What you can do here">
        <div data-side="package">
          <h2>With a package in your hand</h2>
          <Place to="/check" name="Verify a package">
            Take a photo of it and see whether the print fits the record.
          </Place>
          <Place to="/scan" name="Scan its code">
            Read a QR code or barcode, and compare what is in it.
          </Place>
        </div>
        <div data-side="record">
          <h2>With only a name</h2>
          <Place to="/medicines" name="Look up a medicine">
            What it is for, its price beside the same medicine from other companies, and the two lowest prices.
          </Place>
          <Place to="/medicines/rare" name="Rare diseases">
            Medicines for them, and where they are approved.
          </Place>
        </div>
      </nav>

      <section className="band limits">
        <h2>It cannot see what is inside the package</h2>
        <div>
          <p>
            A careful copy can carry the right name, batch number and dates, and still be fake. Only a
            laboratory or the manufacturer can confirm a medicine. MediGuard helps you look closer. It does not
            replace medical advice.
          </p>
          <SampleNotice />
        </div>
      </section>

      <section className="last-step">
        <h2>Check your medicine now</h2>
        <p className="actions">
          <Link to="/check" className="button main-action big">
            Verify a medicine
          </Link>
          <Link to="/about" className="button quiet big">
            How MediGuard works
          </Link>
        </p>
      </section>
    </div>
  );
}

function Place({ to, name, children }) {
  return (
    <p>
      <Link to={to}>{name}</Link>
      {children}
    </p>
  );
}

function Answer({ tone, name, children }) {
  return (
    <div data-tone={tone}>
      <dt>
        <ToneIcon tone={tone} />
        {name}
      </dt>
      <dd>{children}</dd>
    </div>
  );
}
