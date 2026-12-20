import { Link } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import MatchTable from "../components/MatchTable.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import ResultMark from "../components/ResultMark.jsx";
import SampleNotice from "../components/SampleNotice.jsx";

// What the app returned for this sample photo. The wording is the same as on a real result.
const EXAMPLE = [
  {
    field: "medicine_name",
    status: "exact",
    read: "Samplomol 500",
    reference: "Samplomol 500",
    note: "This name is in the records.",
  },
  {
    field: "batch_number",
    status: "exact",
    read: "SMP2401A",
    reference: "SMP2401A",
    note: "This batch is in the records for this medicine.",
  },
  {
    field: "manufacturing_date",
    status: "exact",
    read: "03/2025",
    reference: "2025-03-01",
    note: "The same as the record.",
  },
  {
    field: "expiry_date",
    status: "conflicting",
    read: "02/2030",
    reference: "2028-02-29",
    note: "Different from the record.",
  },
];

export default function AboutPage() {
  const { user } = useAuth();
  return (
    <div className="about">
      <title>MediGuard: check a medicine package from a photo</title>
      <section className="opening">
        <div>
          <h1>Check a medicine package from a photo</h1>
          <p className="lead">
            MediGuard reads the name, batch number and dates on the box, and shows you where they differ from
            its records.
          </p>
          <p className="actions">
            <Link to={user ? "/check" : "/register"} className="button big">
              {user ? "Check a package" : "Create an account"}
            </Link>
            {!user && <Link to="/login">Sign in</Link>}
          </p>
        </div>
        <img
          src="/samples/wrong-expiry-date.jpg"
          width="1600"
          height="1200"
          alt="A sample medicine box. The print reads Samplomol 500, batch SMP2401A, expiry 02/2030."
        />
      </section>

      <section>
        <h2>What it found on this sample box</h2>
        <p>The name and batch number are in the records, but the expiry date was changed by two years.</p>
        <MatchTable fields={EXAMPLE} />
        <p className="example-result">
          Result: <ResultMark status="SUSPICIOUS" />
        </p>
      </section>

      <section>
        <h2>The three results</h2>
        <dl className="meanings">
          <div>
            <dt>
              <ResultMark status="APPEARS_GENUINE" />
            </dt>
            <dd>The name, batch number and expiry date agree with a record. This is not proof.</dd>
          </div>
          <div>
            <dt>
              <ResultMark status="SUSPICIOUS" />
            </dt>
            <dd>Something printed on the package disagrees with its record. Ask a pharmacist before using it.</dd>
          </div>
          <div>
            <dt>
              <ResultMark status="UNABLE_TO_VERIFY" />
            </dt>
            <dd>
              The photo could not be read, or there is no record to compare with. This says nothing bad about
              the medicine.
            </dd>
          </div>
        </dl>
      </section>

      <section>
        <h2>How a check works</h2>
        <p>
          First the photo is tested for blur, darkness and reflections. If the print cannot be read, you get
          tips for a better photo and no verdict. Then the text is read, and each detail is compared with the
          record for that batch.
        </p>
        <p>
          Fixed rules decide the result, so the same evidence always gives the same answer. A missing record or
          an unreadable date never counts against a medicine.
        </p>
      </section>

      <PhotoTips heading="How to take the photo" />

      <section>
        <h2>Who it is for</h2>
        <dl className="meanings">
          <div>
            <dt>Anyone with a medicine</dt>
            <dd>Check a package, keep your earlier results, and report one that looks wrong.</dd>
          </div>
          <div>
            <dt>Pharmacists and healthcare professionals</dt>
            <dd>See suspicious results from everyone and add what you know. An admin sets up this access.</dd>
          </div>
          <div>
            <dt>Admins</dt>
            <dd>Keep the records up to date and answer reports.</dd>
          </div>
        </dl>
      </section>

      <section>
        <h2>What it cannot do</h2>
        <p>
          MediGuard cannot see what is inside a package. A careful copy can carry the right name, batch number
          and dates, and still be fake. Only a laboratory or the manufacturer can confirm a medicine.
        </p>
        <SampleNotice />
      </section>

      <section>
        <h2>Your photos</h2>
        <p>
          Only you and the admins can open your photos. If a result is suspicious, pharmacists and healthcare
          professionals with an account can see that photo and result too, without your name.
        </p>
      </section>
    </div>
  );
}
