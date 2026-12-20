import CheckForm from "../components/CheckForm.jsx";
import Page from "../components/Page.jsx";
import PhotoTips from "../components/PhotoTips.jsx";
import SampleNotice from "../components/SampleNotice.jsx";

export default function CheckPage() {
  return (
    <Page title="Check a package" wide>
      <div className="check-layout">
        <CheckForm showSamples />
        <div className="check-help">
          <SampleNotice />
          <PhotoTips />
          <section>
            <h2>Who sees your photo</h2>
            <p>
              You and the admins. If the result is suspicious, pharmacists and healthcare professionals with a
              MediGuard account can also see the photo and the result, without your name.
            </p>
          </section>
        </div>
      </div>
    </Page>
  );
}
