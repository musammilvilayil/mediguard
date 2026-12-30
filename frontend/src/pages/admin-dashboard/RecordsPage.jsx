import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import ConfirmButton from "../../components/ConfirmButton.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import RecordForm from "../../components/RecordForm.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { addRecord, changeRecord, deleteRecord, getRecords } from "../../services/api.js";
import { count } from "../../utils/text.js";
import NotFoundPage from "../home/NotFoundPage.jsx";
import { KINDS } from "./kinds.jsx";

const PAGE = 20;

/** One page for all records that are only searched, added, changed and deleted. */
export default function RecordsPage() {
  const { kind } = useParams();
  return Object.hasOwn(KINDS, kind) ? <Records key={kind} path={KINDS[kind].path ?? kind} kind={KINDS[kind]} /> : <NotFoundPage />;
}

function Records({ path, kind }) {
  const [params, setParams] = useSearchParams();
  const state = params.get("state") ?? "";
  const { query, field } = useSearch(params.get("q") ?? "");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(null); // "new" or a record
  const [saved, setSaved] = useState("");
  useEffect(() => setOffset(0), [query, state]);
  const request = useRequest(
    (signal) => getRecords(path, { q: query, state, limit: PAGE, offset }, signal),
    [path, query, state, offset],
  );
  const remove = useSubmit(async (id) => {
    await deleteRecord(path, id);
    return true;
  });
  const plain = kind.plain ?? kind.name;
  const change = (next) => {
    setSaved("");
    setEditing(next);
  };
  function done(message) {
    setSaved(message);
    setEditing(null);
    request.reload();
  }

  return (
    <Page
      title={kind.title}
      intro={kind.intro}
      actions={
        editing !== "new" && (
          <button type="button" onClick={() => change("new")}>
            Add a {kind.one}
          </button>
        )
      }
    >
      {editing && (
        <section className="editor" key={editing === "new" ? "new" : editing[kind.id]}>
          <h2>{editing === "new" ? `New ${kind.one}` : plain(editing)}</h2>
          <RecordForm
            fields={kind.fields}
            start={editing === "new" ? kind.start : editing}
            save={(body) =>
              editing === "new" ? addRecord(path, body) : changeRecord(path, editing[kind.id], body)
            }
            saveLabel={`Save ${kind.one}`}
            onCancel={() => setEditing(null)}
            onSaved={() => done(`The ${kind.one} was saved.`)}
          />
        </section>
      )}
      <p role="status" className={saved ? "note" : "visually-hidden"}>
        {saved}
      </p>
      <div className="filters row" role="search">
        <FormField label={kind.search} type="search" maxLength={100} {...field} />
        {kind.states && (
          <FormField
            label="Show"
            as="select"
            value={state}
            onChange={(event) => setParams(event.target.value ? { state: event.target.value } : {})}
          >
            <option value="">All</option>
            {kind.states.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </FormField>
        )}
      </div>
      <ErrorNote error={remove.error} />
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">{query || state ? "Nothing fits this search." : "There is nothing here yet."}</p>
          ) : (
            <>
              <div className="list-head">
                <p role="status">{count(total, kind.one)}</p>
                {path !== "sources" && <Link to="/admin/imports">Import many from a file</Link>}
              </div>
              <div className="wide-table">
                <table className="stacking">
                  <caption className="visually-hidden">{kind.title}</caption>
                  <thead>
                    <tr>
                      <th scope="col">Name</th>
                      {kind.columns.map(([label]) => (
                        <th key={label} scope="col">
                          {label}
                        </th>
                      ))}
                      <th scope="col">
                        <span className="visually-hidden">Actions</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((row) => (
                      <tr key={row[kind.id]}>
                        <th scope="row">{kind.name(row)}</th>
                        {kind.columns.map(([label, show]) => (
                          <td key={label} data-label={label}>
                            <div>{show(row)}</div>
                          </td>
                        ))}
                        <td>
                          <div className="actions">
                            <button
                              type="button"
                              className="quiet"
                              onClick={() => {
                                change(row);
                                window.scrollTo({ top: 0 });
                              }}
                            >
                              Edit<span className="visually-hidden"> {plain(row)}</span>
                            </button>
                            <ConfirmButton
                              label="Delete"
                              question={`Delete this ${kind.one}? This cannot be undone.`}
                              confirmLabel={`Delete ${kind.one}`}
                              busy={remove.busy}
                              onConfirm={async () =>
                                (await remove.submit(row[kind.id])) && done(`The ${kind.one} was deleted.`)
                              }
                            />
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}
