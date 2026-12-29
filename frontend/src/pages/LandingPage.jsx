import { Link } from "react-router";

import FourSteps from "../components/FourSteps.jsx";
import ResultMark, { ToneIcon } from "../components/ResultMark.jsx";
import SampleNotice from "../components/SampleNotice.jsx";
import ScanDemo from "../components/ScanDemo.jsx";

/** The first page for visitors. People with an account see their own start page instead. */
export default function LandingPage() {
  return (
    <div className="page landing">
      <title>MediGuard: verify a medicine package from a photo</title>
      <ScanDemo>
        <div className="opening">
          <h1>Check a medicine package from a photo</h1>
          <p className="lead">See where the name, batch number and dates on the box differ from the records.</p>
          <p className="actions">
            <Link to="/check" className="button main-action big">
              Verify a medicine
            </Link>
          </p>
        </div>
      </ScanDemo>

      <section className="more-tools">
        <h2>More than the print on the box</h2>
        <ul>
          <Tool to="/scan" name="Scan the code">
            See what a QR code on the package says, and whether it is in the records.
          </Tool>
          <Tool to="/medicines" name="Look up a medicine">
            Ingredients, uses, precautions and interactions, each with its source.
          </Tool>
          <Tool to="/medicines/rare" name="Rare disease medicines">
            Approval and supply in India and in other regions, kept apart.
          </Tool>
        </ul>
        <p>
          All of this works without an account. After a verification you can also compare the price with other products
          of exactly the same formulation.
        </p>
      </section>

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

function Tool({ to, name, children }) {
  return (
    <li>
      <h3>
        <Link to={to}>{name}</Link>
      </h3>
      <p>{children}</p>
    </li>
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
