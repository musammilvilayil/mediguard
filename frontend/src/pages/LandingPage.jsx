import { Link } from "react-router";

import FourSteps from "../components/FourSteps.jsx";
import ResultMark, { ToneIcon } from "../components/ResultMark.jsx";
import SampleNotice from "../components/SampleNotice.jsx";
import ScanDemo from "../components/ScanDemo.jsx";
import Strip from "../components/Strip.jsx";

/** The first page for visitors. People with an account see their own start page instead. */
export default function LandingPage() {
  return (
    <div className="page landing">
      <title>MediGuard: verify a medicine package from a photo</title>
      <div className="band hero">
        <div>
          <div className="hero-words">
            <h1>Is it what it says?</h1>
            <p className="lead">
              Take a photo of a medicine package. MediGuard reads the batch number and the dates, and shows where they
              differ from the records.
            </p>
            <Link to="/check" className="button main-action big">
              Verify a medicine
            </Link>
          </div>
          <Strip />
        </div>
      </div>

      <ScanDemo>
        <div className="opening">
          <h2>One wrong date is enough</h2>
          <p className="lead">
            This box says 2030. The record of its batch says 2028. Choose another sample box to see the other answers.
          </p>
        </div>
      </ScanDemo>

      <section>
        <h2>From a photo to an answer in four steps</h2>
        <FourSteps />
      </section>

      <section className="difference">
        <div className="print" role="img" aria-label="Package 02/2030, record 02/2028">
          <p>
            02/20<mark>30</mark>
          </p>
          <p>
            02/20<mark>28</mark>
          </p>
        </div>
        <div>
          <h2>Two characters were changed on that box</h2>
          <p>
            The name and the batch number are right, so it is easy to miss. MediGuard puts the print above the
            record and marks every character that differs.
          </p>
        </div>
      </section>

      <section className="band answers-band">
        <h2>You get one of three answers</h2>
        <dl className="big-answers">
          <Answer tone="genuine" name="Appears genuine">
            The name, batch number and expiry date agree with a record. This is not proof.
          </Answer>
          <Answer tone="suspicious" name="Suspicious">
            Something printed on the package disagrees with its record. You can send it to a healthcare professional.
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
        <h2>Have a package in your hand?</h2>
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
