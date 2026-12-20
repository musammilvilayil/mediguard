import { Link } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import ResultMark, { ToneIcon } from "../components/ResultMark.jsx";
import SampleNotice from "../components/SampleNotice.jsx";
import ScanDemo from "../components/ScanDemo.jsx";

export default function AboutPage() {
  const { user } = useAuth();
  const start = { to: user ? "/check" : "/register", label: user ? "Check a package" : "Create an account" };
  return (
    <div className="page landing">
      <title>MediGuard: check a medicine package from a photo</title>
      <ScanDemo>
        <div className="opening">
          <h1>Check a medicine package from a photo</h1>
          <p className="lead">See where the name, batch number and dates on the box differ from the records.</p>
          <p className="actions">
            <Link to={start.to} className="button main-action big">
              {start.label}
            </Link>
          </p>
        </div>
      </ScanDemo>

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
            Something printed on the package disagrees with its record. Ask a pharmacist before using it.
          </Answer>
          <Answer tone="unable" name="Unable to verify">
            The photo could not be read, or there is no record. This says nothing bad about the medicine.
          </Answer>
        </dl>
      </section>

      <section className="photo-pair">
        <div>
          <h2>A photo it cannot read gets no verdict</h2>
          <p>Blur, darkness and reflections are tested first. If the print is lost, you get tips instead.</p>
          <ul className="tips">
            <li>Show the name, the batch number and the expiry date in one photo.</li>
            <li>Use daylight or a bright room, without the flash.</li>
            <li>Tilt shiny strips until the reflection moves off the print.</li>
            <li>Tap the print on your screen to focus, and hold still.</li>
          </ul>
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

      <section className="columns">
        <div>
          <h2>Fixed rules decide</h2>
          <p>
            The same evidence always gives the same answer. A missing record or an unreadable date never counts
            against a medicine, and a computer’s impression of the package alone never makes it suspicious.
          </p>
        </div>
        <div>
          <h2>Your photos stay private</h2>
          <p>
            Only you and the admins can open them. If a result is suspicious, pharmacists and healthcare
            professionals with an account can see that photo and result too, without your name. Old photos are
            deleted. Each result says when.
          </p>
        </div>
      </section>

      <section className="who">
        <h2>Who uses it</h2>
        <dl>
          <div>
            <dt>Anyone with a medicine</dt>
            <dd>Check a package, keep your earlier results, and report one that looks wrong.</dd>
          </div>
          <div>
            <dt>Pharmacists</dt>
            <dd>Go through suspicious packages from everyone and write down what you know about them.</dd>
          </div>
          <div>
            <dt>Healthcare professionals</dt>
            <dd>See which details differ most, open the full analysis of a check, and download the lists.</dd>
          </div>
          <div>
            <dt>Admins</dt>
            <dd>Keep the records right and answer every report.</dd>
          </div>
        </dl>
      </section>

      <section className="band limits">
        <h2>It cannot see what is inside the package</h2>
        <div>
          <p>
            A careful copy can carry the right name, batch number and dates, and still be fake. Only a
            laboratory or the manufacturer can confirm a medicine.
          </p>
          <SampleNotice />
        </div>
      </section>

      <section className="last-step">
        <h2>Have a package in your hand?</h2>
        <p>
          <Link to={start.to} className="button main-action big">
            {start.label}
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
