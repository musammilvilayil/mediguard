import { useState } from "react";
import { Link } from "react-router";

import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { SourcePicker } from "../../components/RecordForm.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { downloadTemplate, getDatasets, getImports, importFile } from "../../services/api.js";
import { count, formatMoment } from "../../utils/text.js";

const PAGE = 20;

/** Many records at once, from a CSV or Excel file. */
export default function ImportsPage() {
  const [offset, setOffset] = useState(0);
  const datasets = useRequest(getDatasets, []);
  const log = useRequest((signal) => getImports({ limit: PAGE, offset }, signal), [offset]);
  const titles = Object.fromEntries((datasets.data ?? []).map(({ dataset, title }) => [dataset, title]));
  return (
    <Page
      title="Import a file"
      intro="New rows are added and known ones are updated. Rows with a mistake are left out and named."
    >
      <Loaded request={datasets}>{(kinds) => <ImportForm kinds={kinds} onDone={log.reload} />}</Loaded>
      <section>
        <h2>Earlier imports</h2>
        <Loaded request={log}>
          {({ total, items }) =>
            total === 0 ? (
              <p className="empty">Nothing was imported yet.</p>
            ) : (
              <>
                <table className="stacking">
                  <caption className="visually-hidden">Earlier imports</caption>
                  <thead>
                    <tr>
                      <th scope="col">Records</th>
                      <th scope="col">Source</th>
                      <th scope="col">Result</th>
                      <th scope="col">Imported</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((entry) => (
                      <tr key={entry.sync_id}>
                        <th scope="row">
                          {titles[entry.dataset] ?? entry.dataset}
                          {entry.file_name && <span className="aside">{entry.file_name}</span>}
                        </th>
                        <td data-label="Source">{entry.source_name ?? "Several"}</td>
                        <td data-label="Result">
                          <div>
                            <Outcome entry={entry} />
                          </div>
                        </td>
                        <td data-label="Imported">
                          <div>
                            {formatMoment(entry.created_at)}
                            <span className="aside">{entry.imported_by ?? "Came with MediGuard"}</span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
              </>
            )
          }
        </Loaded>
      </section>
    </Page>
  );
}

function ImportForm({ kinds, onDone }) {
  const [dataset, setDataset] = useState(kinds[0].dataset);
  const [source, setSource] = useState("");
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const { submit, busy, error, clearError } = useSubmit(importFile);
  const template = useSubmit(downloadTemplate);
  const kind = kinds.find((item) => item.dataset === dataset);
  return (
    <section className="editor">
      <form
        className="record-form"
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          setResult(null);
          const done = await submit(dataset, source, file);
          if (!done) return;
          setResult(done);
          setFile(null);
          form.reset();
          onDone();
        }}
      >
        <FormField
          label="What the file holds"
          as="select"
          value={dataset}
          onChange={(event) => {
            setDataset(event.target.value);
            clearError();
          }}
        >
          {kinds.map((item) => (
            <option key={item.dataset} value={item.dataset}>
              {item.title}
            </option>
          ))}
        </FormField>
        <SourcePicker label="Where it comes from" required value={source} onChange={(event) => setSource(event.target.value)} />
        <FormField
          label="File, .csv or .xlsx"
          type="file"
          accept=".csv,.xlsx"
          required
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        />
        <div className="actions">
          <button type="submit" disabled={busy || !file}>
            {busy ? "Importing…" : "Import file"}
          </button>
          <button type="button" className="quiet" disabled={template.busy} onClick={() => template.submit(dataset)}>
            Download an empty file
          </button>
          <Link to="/admin/sources">Add a source</Link>
        </div>
        <ErrorNote error={error ?? template.error} />
      </form>
      {result && (
        <div className="note" role="status">
          <Outcome entry={result} open />
        </div>
      )}
      <details>
        <summary>Columns of this file</summary>
        <p>
          <strong>Needed:</strong> <span className="print">{kind.needed.join(", ")}</span>
        </p>
        <p>
          <strong>Can be left out:</strong> <span className="print">{kind.optional.join(", ")}</span>
        </p>
        <p className="aside">
          Dates are written as 2026-12-31. Only import data that you are allowed to use, and check its licence first.
        </p>
      </details>
    </section>
  );
}

function Outcome({ entry, open }) {
  return (
    <>
      <p>
        {entry.rows_added} added, {entry.rows_updated} updated
        {entry.rows_rejected > 0 && `, ${count(entry.rows_rejected, "row")} left out`}
      </p>
      {entry.problems.length > 0 && (
        <details open={open}>
          <summary>What was wrong</summary>
          <ul className="tips">
            {entry.problems.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </details>
      )}
    </>
  );
}
