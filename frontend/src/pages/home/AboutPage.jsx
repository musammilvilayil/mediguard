import { Link } from "react-router";

import Page from "../../components/Page.jsx";
import SampleNotice from "../../components/SampleNotice.jsx";
import { useFeatures } from "../../hooks/useFeatures.js";

/** Technology, scope and limitations, for people who want to know how far to trust it. */
export default function AboutPage() {
  const { gemini } = useFeatures();
  return (
    <Page
      title="About MediGuard"
      intro="MediGuard compares a medicine package with reference records, shows where the two differ, and lets a healthcare professional look at the doubtful ones."
    >
      <section className="parts">
        <h2>What happens to a photo</h2>
        <dl>
          <Part name="Photo quality" with="OpenCV">
            Sharpness, light, contrast, reflections and size give a score from 0 to 100. A photo that is too small
            or has no contrast is not read at all.
          </Part>
          <Part name="Finding the package" with="YOLOv8n">
            A model that was trained with 3,813 photos of medicine packages marks where the package is. If it finds
            none, the app asks for another photo. Without the model, OpenCV looks for the area with the most print.
          </Part>
          <Part name="Reading the print" with="RapidOCR">
            The text is read line by line. Fixed rules pick out the name, strength, manufacturer, batch number and
            dates. You can correct all of them.
          </Part>
          <Part name="QR code" with="OpenCV and ZXing">
            A code is only one more piece of evidence, because anyone can print one. If it names another batch than
            the print, the package is suspicious. The QR scanner reads a code by itself and compares it with the same records.
          </Part>
          <Part name="The look of the package" with="EfficientNet or ResNet">
            Both were trained to compare a package with counterfeit examples. The one tested on photos from new
            sources was not reliable. The app therefore uses neither, and the look is not checked.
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

      <section className="parts">
        <h2>Where the medicine information comes from</h2>
        <dl>
          <Part name="Uses, precautions, interactions" with="openFDA drug labels">
            Texts of approved labels in the United States, shown with their date. Uses that are approved in India can
            differ.
          </Part>
          <Part name="Rare disease medicines" with="EMA, FDA, Orphanet, CDSCO">
            Approval, orphan designation, marketing and supply are separate facts, each with its source and the day it
            was checked. Nobody gives MediGuard live stock, so it never says that a pharmacy has a medicine.
          </Part>
          <Part name="Prices" with="Jan Aushadhi, NPPA">
            A small selection of published prices, with source and date. A government ceiling price is a legal limit and
            is shown apart from the prices of products.
          </Part>
          <Part name="Demonstration data" with="Made up">
            Invented medicines, batches, codes and prices are marked as demonstration data wherever they appear.
          </Part>
        </dl>
      </section>

      <div className="columns">
        <section>
          <h2>Who can see a photo</h2>
          <p>
            You and the admins. Nobody else, unless you ask for an expert review. Then the healthcare professional who
            gets your request sees the photo, the result, your name and how to reach you.
          </p>
          <p>
            Photos and the text read from them are deleted after a while. Each result says when. A package that was
            sent for an expert review is kept, so that the answer can still be read with it.
          </p>
        </section>
        <section>
          <h2>Who uses it</h2>
          <p>
            Anyone can verify a package, scan a code, search for medicines and compare prices without an account. An
            account is only needed to ask for an expert review. Healthcare professionals answer the requests that an
            admin gives them. Admins also keep the records right.
          </p>
        </section>
      </div>
      <p>
        <Link to="/check" className="button main-action big">
          Verify a medicine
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
