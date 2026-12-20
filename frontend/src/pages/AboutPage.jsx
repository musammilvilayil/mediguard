import { Link } from "react-router";

import Page from "../components/Page.jsx";
import SampleNotice from "../components/SampleNotice.jsx";
import { useFeatures } from "../hooks/useFeatures.js";

/** Technology, scope and limitations, for people who want to know how far to trust it. */
export default function AboutPage() {
  const { gemini } = useFeatures();
  return (
    <Page
      title="About MediGuard"
      intro="MediGuard compares the print on a medicine package with reference records, and shows where the two differ."
    >
      <section className="parts">
        <h2>What happens to a photo</h2>
        <dl>
          <Part name="Photo quality" with="OpenCV">
            Sharpness, light, contrast, reflections and size give a score from 0 to 100. A photo that is too small
            or has no contrast is not read at all.
          </Part>
          <Part name="Finding the package" with="YOLOv8n or OpenCV">
            The app marks where the package seems to be. This version has no detector that was trained on medicine
            boxes, so it always reads the whole photo as well.
          </Part>
          <Part name="Reading the print" with="RapidOCR">
            The text is read line by line. Fixed rules pick out the name, strength, manufacturer, batch number and
            dates. You can correct all of them.
          </Part>
          <Part name="QR code" with="OpenCV">
            A code is only one more piece of evidence, because anyone can print one. If it names another batch than
            the print, you are told.
          </Part>
          <Part name="The look of the package" with="EfficientNet or ResNet">
            A visual model can give a score once somebody has trained it. This version comes without trained
            weights, so the look is not checked.
          </Part>
          <Part name="Second opinion" with={gemini ? "Gemini, switched on" : "Gemini, not configured"}>
            With a key from Google, Gemini can look at the photo too and search the web for the medicine’s name.
            It gets the photo and the name, and nothing about you. It can never decide the result alone.
          </Part>
          <Part name="The answer" with="Fixed rules">
            The details are compared with the record of that batch. The same evidence always gives the same answer.
            An unreadable date or a missing record never counts against a medicine.
          </Part>
        </dl>
      </section>

      <section className="parts">
        <h2>What it cannot do</h2>
        <dl>
          <Part name="Prove that a medicine is real">
            A good copy can carry correct print. “Appears genuine” means only that the print fits a record.
          </Part>
          <Part name="Prove that a medicine is fake">
            Records can be out of date, and print can be misread. “Suspicious” means that a person should look.
          </Part>
          <Part name="Look inside">It sees the outside of the package. It does not test tablets or liquids.</Part>
          <Part name="Give medical advice">
            Ask a pharmacist or a doctor before you change how you take a medicine.
          </Part>
        </dl>
        <SampleNotice />
      </section>

      <div className="columns">
        <section>
          <h2>Who can see a photo</h2>
          <p>
            You and the admins. If a result is suspicious, pharmacists and healthcare professionals with an account
            can see that photo and result too, without your name.
          </p>
          <p>Photos and the text read from them are deleted after a while. Each result says when.</p>
        </section>
        <section>
          <h2>Who uses it</h2>
          <p>
            Anyone can check a package and ask for a review of the result. Pharmacists and healthcare professionals
            go through suspicious packages and add what they know. Admins keep the records right and answer every
            review.
          </p>
        </section>
      </div>
      <p>
        <Link to="/check" className="button main-action big">
          Check a package
        </Link>
      </p>
    </Page>
  );
}

function Part({ name, with: tool, children }) {
  return (
    <div>
      <dt>
        {name}
        {tool && <span className="aside">{tool}</span>}
      </dt>
      <dd>{children}</dd>
    </div>
  );
}
