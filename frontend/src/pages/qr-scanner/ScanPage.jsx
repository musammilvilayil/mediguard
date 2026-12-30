import { useRef, useState } from "react";
import { Link } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import CodeCamera from "../../components/CodeCamera.jsx";
import Facts from "../../components/Facts.jsx";
import { ErrorNote, Loaded, Loading } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import { problemWith } from "../../components/PhotoButtons.jsx";
import { Mark, ToneIcon } from "../../components/ResultMark.jsx";
import SourceNote from "../../components/SourceNote.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { getMyScans, reportScan, scanCode, scanPhoto } from "../../services/api.js";
import { count, formatDay, formatMoment, SCAN_REVIEWS, SCANS } from "../../utils/text.js";
import { basicFacts } from "../medicine-search/MedicinePage.jsx";

const FORMATS = {
  GS1: "GS1 code",
  GS1_DIGITAL_LINK: "GS1 web link",
  STRUCTURED_TEXT: "Text with labels",
  OTHER: "Other text",
};

const SAMPLES = [
  ["registered-batch", "Code of a batch"],
  ["registered-package", "Code of one numbered package"],
  ["other-expiry-date", "Another expiry date"],
  ["unknown-batch", "Batch not in the records"],
  ["no-medicine", "Not a medicine code"],
];

/** A code from the camera or from a photo, compared with the medicine records. */
export default function ScanPage() {
  const { user } = useAuth();
  const [camera, setCamera] = useState(false);
  const [problem, setProblem] = useState(null);
  const [scan, setScan] = useState(null);
  const file = useRef(null);
  const sending = useSubmit(async (send, value) => {
    const found = await send(value);
    setScan(found);
    return found;
  });

  function send(action, value) {
    setCamera(false);
    setProblem(null);
    setScan(null);
    sending.submit(action, value);
  }
  function chosen(photo) {
    if (!photo) return;
    const wrong = problemWith(photo);
    if (wrong) setProblem(wrong);
    else send(scanPhoto, photo);
  }

  async function sample(name) {
    const response = await fetch(`/samples/codes/${name}.png`).catch(() => null);
    if (response?.ok) chosen(new File([await response.blob()], `${name}.png`, { type: "image/png" }));
    else setProblem("The sample could not be loaded. Try again.");
    window.scrollTo({ top: 0 });
  }

  const buttons = (
    <div className="actions">
      <button
        type="button"
        className="main-action big"
        disabled={sending.busy}
        onClick={() => {
          setProblem(null);
          setScan(null);
          sending.clearError();
          setCamera(true);
        }}
      >
        {scan ? "Scan another code" : "Start the camera"}
      </button>
      <button type="button" className="quiet big" disabled={sending.busy} onClick={() => file.current.click()}>
        Upload a photo of a code
      </button>
    </div>
  );

  return (
    <Page
      title="Medicine QR Scanner"
      intro="Scan the QR or Data Matrix code on a medicine package to see what it says and whether it is in the records."
    >
      <input
        ref={file}
        type="file"
        accept="image/jpeg,image/png"
        hidden
        aria-label="Photo of a code"
        onChange={(event) => {
          chosen(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      {camera ? (
        <CodeCamera
          onFound={(text) => send(scanCode, text)}
          onProblem={(message) => {
            setCamera(false);
            setProblem(message);
          }}
          onStop={() => setCamera(false)}
        />
      ) : (
        !scan && (
          <div
            className="viewfinder"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              if (!sending.busy) chosen(event.dataTransfer.files?.[0]);
            }}
          >
            <p className="lead">Hold the code flat and close, without a reflection.</p>
            {buttons}
          </div>
        )
      )}
      {problem && (
        <p className="note note-error" role="alert">
          {problem}
        </p>
      )}
      {sending.busy && <Loading>Comparing the code with the records…</Loading>}
      <ErrorNote error={sending.error} />
      {scan && (
        <>
          <Result key={scan.scan_id} scan={scan} />
          {buttons}
        </>
      )}
      {!scan && !camera && (
        <section>
          <h2>What a code can tell you</h2>
          <p>
            A code can be copied together with the box. If its details are in the records, that is one thing that fits,
            and no proof that the medicine is genuine. For the print on the package itself, use{" "}
            <Link to="/check">AI Medicine Verification</Link>.
          </p>
        </section>
      )}
      {!camera && (
        <section className="samples codes">
          <h2>No code at hand? Try a sample</h2>
          <p className="aside">Demonstration data. The medicine in these codes does not exist.</p>
          <div>
            {SAMPLES.map(([name, label]) => (
              <button key={name} type="button" disabled={sending.busy} onClick={() => sample(name)}>
                <img src={`/samples/codes/${name}.png`} alt="" width="300" height="300" loading="lazy" />
                <span>{label}</span>
              </button>
            ))}
          </div>
        </section>
      )}
      {user && <MyScans key={scan?.scan_id} />}
    </Page>
  );
}

function Result({ scan }) {
  const { label, tone } = SCANS[scan.scan_status];
  const { decoded, medicine, batch, reference } = scan;
  return (
    <>
      <section className="scan-result" data-tone={tone}>
        <div role="status">
          <h2>
            <ToneIcon tone={tone} />
            {label}
          </h2>
        </div>
        <ul>
          {[...scan.reasons, ...scan.warnings].map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
        <p>
          <strong>{scan.note}</strong>
        </p>
      </section>
      <div className="columns">
        <section>
          <h2>What the code says</h2>
          <Facts
            known
            rows={[
              ["Kind of code", FORMATS[decoded.format]],
              ["Product identification code", decoded.gtin && <span className="print">{decoded.gtin}</span>],
              ["Medicine name", decoded.medicine_name],
              ["Brand name", decoded.brand_name],
              ["Generic name", decoded.generic_name],
              ["Strength", decoded.strength],
              ["Dosage form", decoded.dosage_form],
              ["Manufacturer", decoded.manufacturer],
              ["Batch number", decoded.batch_number && <span className="print">{decoded.batch_number}</span>],
              ["Serial number", decoded.serial_number && <span className="print">{decoded.serial_number}</span>],
              ["Manufacturing date", formatDay(decoded.manufacturing_date)],
              ["Expiry date", formatDay(decoded.expiry_date)],
              ["Licence number", decoded.licence_number],
            ]}
          />
          <div>
            <h3>Decoded content</h3>
            {/* As text only: a link in an unknown code can lead anywhere. */}
            <p className="print decoded">{decoded.content}</p>
          </div>
        </section>
        <section>
          <h2>What the records say</h2>
          {medicine ? (
            <>
              {medicine.is_demo && (
                <p className="note">
                  <strong>Demonstration data.</strong> This medicine is made up for trying MediGuard.
                </p>
              )}
              <Facts
                rows={[
                  ...basicFacts(medicine).filter(([name]) => !["Manufacturer address", "Release type"].includes(name)),
                  ["Batch number", batch && <span className="print">{batch.batch_number}</span>],
                  ["Manufacturing date", formatDay(batch?.manufacturing_date)],
                  ["Expiry date", formatDay(batch?.expiry_date)],
                ]}
              />
              <SourceNote
                source={medicine.source}
                url={medicine.source_url}
                reference={medicine.source_reference}
                verified={medicine.last_verified}
              />
              <p>
                <Link to={`/medicines/${medicine.medicine_id}`}>All information about this medicine</Link>
              </p>
            </>
          ) : (
            <p>No medicine in the records belongs to this code.</p>
          )}
        </section>
      </div>
      {reference && (
        <section>
          <h2>Reference details</h2>
          <Facts
            rows={[
              ["Registered batch", reference.registered_batch],
              ["Registered serial number", reference.registered_serial],
              ["Batch reference", reference.batch_reference],
              ["Note on this code", reference.code_note],
              ["Earlier scans of this code", String(reference.earlier_scans)],
            ]}
          />
        </section>
      )}
      {scan.can_report && <ReportForm id={scan.scan_id} />}
    </>
  );
}

function ReportForm({ id }) {
  const [text, setText] = useState("");
  const [sent, setSent] = useState(false);
  const { submit, busy, error } = useSubmit(reportScan);
  if (sent) return <p className="note" role="status">Your report was sent. An admin will look at this code.</p>;
  return (
    <section>
      <h2>Report a discrepancy</h2>
      <form
        className="narrow-form"
        onSubmit={async (event) => {
          event.preventDefault();
          if (await submit(id, text)) setSent(true);
        }}
      >
        <FormField
          label="What differs between the code and the package?"
          as="textarea"
          rows={4}
          required
          minLength={5}
          maxLength={2000}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <ErrorNote error={error} />
        <button type="submit" disabled={busy}>
          {busy ? "Sending…" : "Send report"}
        </button>
      </form>
    </section>
  );
}

function MyScans() {
  const request = useRequest((signal) => getMyScans({ limit: 10 }, signal), []);
  if (request.data?.total === 0) return null;
  return (
    <section>
      <h2>Your latest scans</h2>
      <Loaded request={request}>
        {({ total, items }) => (
          <>
            <table className="stacking">
              <caption className="visually-hidden">Your latest scans</caption>
              <thead>
                <tr>
                  <th scope="col">Medicine</th>
                  <th scope="col">Result</th>
                  <th scope="col">Batch</th>
                  <th scope="col">Scanned</th>
                  <th scope="col">Report</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.scan_id}>
                    <th scope="row">{item.medicine_name ?? "Not known"}</th>
                    <td>
                      <Mark {...SCANS[item.scan_status]} />
                    </td>
                    <td data-label="Batch" className={item.batch_number ? "print" : undefined}>
                      {item.batch_number ?? "None"}
                    </td>
                    <td data-label="Scanned">{formatMoment(item.scanned_at)}</td>
                    <td data-label="Report">
                      {item.discrepancy_note ? SCAN_REVIEWS[item.review_status] : "None"}
                      {item.admin_remarks && <span className="aside">{item.admin_remarks}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {total > items.length && <p className="aside">The last {items.length} of {count(total, "scan")}.</p>}
          </>
        )}
      </Loaded>
    </section>
  );
}
