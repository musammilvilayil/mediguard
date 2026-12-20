import { useState } from "react";
import { Link, useSearchParams } from "react-router";

import ChecksTable from "../components/ChecksTable.jsx";
import { ErrorNote, Loaded } from "../components/Feedback.jsx";
import FormField from "../components/FormField.jsx";
import Page from "../components/Page.jsx";
import Pager from "../components/Pager.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { useSubmit } from "../hooks/useSubmit.js";
import { downloadHistory, getHistory } from "../services/api.js";
import { count, RESULTS } from "../text.js";

const PAGE = 20;
const FILTERS = ["q", "status", "date_from", "date_to", "flagged"];
const NO_FILTERS = Object.fromEntries(FILTERS.map((name) => [name, ""]));
const SCOPES = {
  mine: { title: "My checks" },
  suspicious: {
    title: "Suspicious checks",
    intro: "Checks by everyone where the package did not agree with the records. Open one to add a note.",
  },
  all: { title: "All checks" },
};

/** The filters live in the address, so a filtered list can be reloaded or bookmarked. */
export default function ChecksPage({ scope }) {
  const [params, setParams] = useSearchParams();
  const filters = Object.fromEntries(FILTERS.map((name) => [name, params.get(name) ?? ""]));
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const [draft, setDraft] = useState(filters);
  const query = { scope, ...filters };
  const request = useRequest(
    (signal) => getHistory({ ...query, limit: PAGE, offset }, signal),
    [scope, params.toString()],
  );
  const { submit: download, busy, error: downloadError } = useSubmit(downloadHistory);
  const filtered = FILTERS.some((name) => filters[name]);

  function apply(next) {
    setDraft(next);
    setParams(Object.entries(next).filter(([, value]) => value));
  }
  function move(to) {
    const next = new URLSearchParams(params);
    next.set("offset", to);
    setParams(next);
    window.scrollTo(0, 0);
  }
  const field = (name) => ({
    value: draft[name],
    onChange: (event) => setDraft({ ...draft, [name]: event.target.value }),
  });

  return (
    <Page title={SCOPES[scope].title} intro={SCOPES[scope].intro} wide>
      <form
        className="filters"
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          apply(draft);
        }}
      >
        <FormField label="Medicine or batch" type="search" maxLength={100} {...field("q")} />
        {scope !== "suspicious" && (
          <FormField label="Result" as="select" {...field("status")}>
            <option value="">Any result</option>
            {Object.entries(RESULTS).map(([value, { label }]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </FormField>
        )}
        <FormField label="From" type="date" {...field("date_from")} />
        <FormField label="To" type="date" {...field("date_to")} />
        <FormField label="Reported" as="select" {...field("flagged")}>
          <option value="">Any</option>
          <option value="true">Reported</option>
          <option value="false">Not reported</option>
        </FormField>
        <div className="actions">
          <button type="submit">Show checks</button>
          {filtered && (
            <button type="button" className="quiet" onClick={() => apply(NO_FILTERS)}>
              Clear filters
            </button>
          )}
        </div>
      </form>

      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <NothingHere filtered={filtered} scope={scope} />
          ) : (
            <>
              <div className="list-head">
                <p role="status">{count(total, "check")}</p>
                <div className="actions">
                  {["csv", "pdf"].map((format) => (
                    <button
                      key={format}
                      type="button"
                      className="quiet"
                      disabled={busy}
                      onClick={() => download(query, format)}
                    >
                      Download {format.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
              <ErrorNote error={downloadError} />
              <ChecksTable items={items} label={SCOPES[scope].title} />
              <Pager total={total} limit={PAGE} offset={offset} onMove={move} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

function NothingHere({ filtered, scope }) {
  if (filtered) return <p className="empty">No checks fit these filters.</p>;
  if (scope !== "mine") return <p className="empty">There are no checks here yet.</p>;
  return (
    <div className="empty">
      <p>You have not checked a package yet.</p>
      <Link to="/check" className="button">
        Check a package
      </Link>
    </div>
  );
}
