import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import ChecksTable from "../components/ChecksTable.jsx";
import { ErrorNote, Loaded } from "../components/Feedback.jsx";
import FormField from "../components/FormField.jsx";
import Page from "../components/Page.jsx";
import Pager from "../components/Pager.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { useSubmit } from "../hooks/useSubmit.js";
import { downloadHistory, getHistory } from "../services/api.js";
import { count, RESULTS } from "../text.js";

const PAGE = 20;
const FILTERS = ["q", "status", "date_from", "date_to", "flagged", "has_notes"];
const NO_FILTERS = Object.fromEntries(FILTERS.map((name) => [name, ""]));
const SCOPES = {
  mine: { title: "My checks" },
  suspicious: {
    title: "Suspicious checks",
    intro: "Checks by everyone where the package did not agree with the records. Open one to write notes.",
  },
  all: { title: "All checks" },
};

/** The filters live in the address, so a filtered list can be reloaded or bookmarked. */
export default function ChecksPage({ scope }) {
  const [params, setParams] = useSearchParams();
  const filters = Object.fromEntries(FILTERS.map((name) => [name, params.get(name) ?? ""]));
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const [text, setText] = useState(filters.q);
  const query = { scope, ...filters };
  const request = useRequest(
    (signal) => getHistory({ ...query, limit: PAGE, offset }, signal),
    [scope, params.toString()],
  );
  const { submit: download, busy, error: downloadError } = useSubmit(downloadHistory);
  const filtered = FILTERS.some((name) => filters[name]);

  function apply(changes) {
    const next = { ...filters, ...changes };
    setParams(Object.entries(next).filter(([, value]) => value), { replace: true });
  }
  // Searches when typing has paused for a moment.
  useEffect(() => {
    if (text.trim() === filters.q) return undefined;
    const timer = setTimeout(() => apply({ q: text.trim() }), 350);
    return () => clearTimeout(timer);
  }, [text]);
  function move(to) {
    const next = new URLSearchParams(params);
    next.set("offset", to);
    setParams(next);
    window.scrollTo(0, 0);
  }
  const field = (name) => ({
    value: filters[name],
    onChange: (event) => apply({ [name]: event.target.value }),
  });

  const clearFilters = filtered && (
    <button
      type="button"
      className="link"
      onClick={() => {
        setText("");
        apply(NO_FILTERS);
      }}
    >
      Clear filters
    </button>
  );

  return (
    <Page title={SCOPES[scope].title} intro={SCOPES[scope].intro}>
      <div className="filters" role="search">
        <FormField
          label="Medicine, batch or manufacturer"
          type="search"
          maxLength={100}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        {scope !== "suspicious" && (
          <fieldset className="choice">
            <legend className="visually-hidden">Result</legend>
            {[["", { label: "All results" }], ...Object.entries(RESULTS)].map(([value, { label, tone }]) => (
              <label key={value}>
                <input
                  type="radio"
                  name="status"
                  checked={filters.status === value}
                  onChange={() => apply({ status: value })}
                />
                {tone && <ToneIcon tone={tone} />}
                {label}
              </label>
            ))}
          </fieldset>
        )}
        <details open={["date_from", "date_to", "flagged", "has_notes"].some((name) => filters[name])}>
          <summary>{scope === "mine" ? "Dates and reviews" : "Dates, reviews and notes"}</summary>
          <div>
            <FormField label="From" type="date" {...field("date_from")} />
            <FormField label="To" type="date" {...field("date_to")} />
            <FormField label="Review requested" as="select" {...field("flagged")}>
              <option value="">Any</option>
              <option value="true">Yes</option>
              <option value="false">No</option>
            </FormField>
            {scope !== "mine" && (
              <FormField label="Professional notes" as="select" {...field("has_notes")}>
                <option value="">Any</option>
                <option value="true">With notes</option>
                <option value="false">Without notes</option>
              </FormField>
            )}
          </div>
        </details>
      </div>

      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <NothingHere scope={scope}>{clearFilters}</NothingHere>
          ) : (
            <>
              <div className="list-head">
                <p role="status">
                  <strong>{count(total, "check")}</strong>
                  {" "}
                  {clearFilters}
                </p>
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
              <ChecksTable items={items} label={SCOPES[scope].title} everyone={scope !== "mine"} />
              <Pager total={total} limit={PAGE} offset={offset} onMove={move} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

function NothingHere({ scope, children }) {
  if (children) {
    return (
      <div className="empty">
        <p>No checks fit these filters.</p>
        {children}
      </div>
    );
  }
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
