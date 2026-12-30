import { Link, useSearchParams } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import NotAdvice from "../../components/NotAdvice.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import SearchBox from "../../components/SearchBox.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { findMedicines } from "../../services/api.js";
import { count } from "../../utils/text.js";
import Sections from "./Sections.jsx";

const PAGE = 20;
const EXAMPLES = ["Paracetamol", "Metformin", "Amoxicillin", "Atorvastatin"];

/** The words are in the address, so a search can be reloaded, and "back" returns to it. */
export default function MedicinesPage() {
  const [params, setParams] = useSearchParams();
  const query = params.get("q")?.trim() ?? "";
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  return (
    <Page
      title="Medicine Information Search"
      intro="Look up what a medicine contains, what it is approved for, and how to use it with care."
      head={
        <>
          <Sections />
          <SearchBox
            label="Medicine, brand, generic name or active ingredient"
            hint="Part of a name is enough."
            value={query}
            onSearch={(q) => setParams(q ? { q } : {})}
          />
        </>
      }
    >
      {query.length < 2 ? (
        <section>
          <h2>Try one of these</h2>
          <p className="choice">
            {EXAMPLES.map((name) => (
              <Link key={name} to={`/medicines?${new URLSearchParams({ q: name })}`}>
                {name}
              </Link>
            ))}
          </p>
        </section>
      ) : (
        <Results
          query={query}
          offset={offset}
          onMove={(next) => {
            setParams({ q: query, offset: next });
            window.scrollTo(0, 0);
          }}
        />
      )}
      <NotAdvice />
    </Page>
  );
}

function Results({ query, offset, onMove }) {
  const request = useRequest(
    (signal) => findMedicines({ q: query, limit: PAGE, offset }, signal),
    [query, offset],
  );
  return (
    <Loaded request={request}>
      {({ total, items }) =>
        total === 0 ? (
          <div className="empty">
            <p>No medicine in the records has “{query}” in its name or ingredients.</p>
            <p className="aside">
              The list is a selection and does not hold every medicine. A missing name says nothing about a package.
            </p>
          </div>
        ) : (
          <section>
            <div role="status">
              <h2>
                {count(total, "medicine")} for “{query}”
              </h2>
            </div>
            <ul className="hits">
              {items.map((item) => (
                <li key={item.medicine_id}>
                  <div>
                    <h3>
                      <Link to={`/medicines/${item.medicine_id}`}>{item.medicine_name}</Link>
                    </h3>
                    <p>{[item.generic_name, item.strength, item.dosage_form].filter(Boolean).join(", ")}</p>
                    <p className="aside">{item.manufacturer}</p>
                  </div>
                  <p className="aside">
                    {[
                      item.is_demo && "Sample, not a real medicine",
                      item.is_rare && "Also in the rare disease section",
                      item.has_information && "With medical information",
                    ]
                      .filter(Boolean)
                      .join(". ")}
                  </p>
                </li>
              ))}
            </ul>
            <Pager total={total} limit={PAGE} offset={offset} onMove={onMove} />
          </section>
        )
      }
    </Loaded>
  );
}
