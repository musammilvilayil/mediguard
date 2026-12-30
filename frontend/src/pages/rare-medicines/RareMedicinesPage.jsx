import { Link, useSearchParams } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import SearchBox from "../../components/SearchBox.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { findRareMedicines, getRareFilters } from "../../services/api.js";
import { COUNTRY_APPROVAL, count, formatDay, MARKETING, ORPHAN, SUPPLY } from "../../utils/text.js";
import Sections from "../medicine-search/Sections.jsx";

const PAGE = 20;
const FILTERS = ["q", "manufacturer", "country", "status"];
const STATUSES = [
  ["APPROVED_IN_COUNTRY", COUNTRY_APPROVAL.APPROVED_IN_COUNTRY],
  ["NOT_APPROVED_IN_SOURCE", COUNTRY_APPROVAL.NOT_APPROVED_IN_SOURCE],
  ["INVESTIGATIONAL", "Investigational: studied in trials"],
  ["ORPHAN_DESIGNATED", ORPHAN.ORPHAN_DESIGNATED],
  ["MARKETED", MARKETING.MARKETED],
  ["SUPPLY_CONFIRMED", SUPPLY.SUPPLY_CONFIRMED],
  ["SUPPLY_NOT_CONFIRMED", SUPPLY.SUPPLY_NOT_CONFIRMED],
  ["STATUS_UNKNOWN", COUNTRY_APPROVAL.STATUS_UNKNOWN],
];

/** A curated list of medicines. It searches names of medicines, never diseases. */
export default function RareMedicinesPage() {
  const [params, setParams] = useSearchParams();
  const filtersIn = (from) => Object.fromEntries(FILTERS.map((name) => [name, from.get(name) ?? ""]));
  const filters = filtersIn(params);
  const offset = Math.max(0, Number(params.get("offset")) || 0);
  const known = useRequest(getRareFilters, []);
  const request = useRequest(
    (signal) => findRareMedicines({ ...filters, limit: PAGE, offset }, signal),
    [params.toString()],
  );
  // The page follows its address a moment later. A second filter chosen in that moment must not undo the first.
  const apply = (changes) => {
    const now = filtersIn(new URLSearchParams(window.location.search));
    setParams(Object.entries({ ...now, ...changes }).filter(([, value]) => value));
  };
  const field = (name) => ({ value: filters[name], onChange: (event) => apply({ [name]: event.target.value }) });
  const countries = known.data?.countries ?? [];

  return (
    <Page
      title="Rare Disease-Related Medicines"
      intro="A selected list of medicines used in rare diseases, with their status in India and in other regions."
      head={
        <>
          <Sections />
          <SearchBox
            label="Medicine, brand, generic name or active ingredient"
            hint="Search for a medicine. Names of diseases are not searched."
            value={filters.q}
            rare
            onSearch={(q) => apply({ q })}
          />
        </>
      }
    >
      <div className="filters row">
        <FormField label="Manufacturer" as="select" {...field("manufacturer")}>
          <option value="">Any manufacturer</option>
          {known.data?.manufacturers.map((name) => <option key={name}>{name}</option>)}
        </FormField>
        <FormField label="Country or region" as="select" {...field("country")}>
          <option value="">Anywhere</option>
          {countries.map(({ code, name }) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </FormField>
        <FormField label="Status" as="select" {...field("status")}>
          <option value="">Any status</option>
          {STATUSES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </FormField>
      </div>
      <Loaded request={request}>
        {({ total, items }) => (
          <section>
            <div role="status">
              <h2>{total === 0 ? "No medicine fits" : count(total, "medicine")}</h2>
            </div>
            {total === 0 && (
              <div className="empty">
                <p>
                  The list is a selection, so a medicine can exist without being here.
                  {filters.status === "SUPPLY_CONFIRMED" && " No source confirms the supply of any medicine in it yet."}
                </p>
                <button type="button" className="quiet" onClick={() => setParams({})}>
                  Show the whole list
                </button>
              </div>
            )}
            <ul className="hits">
              {items.map((item) => (
                <li key={item.medicine_id}>
                  <div>
                    <h3>
                      <Link to={`/medicines/rare/${item.medicine_id}`}>{item.medicine_name}</Link>
                    </h3>
                    <p>{[item.generic_name, item.dosage_form].filter(Boolean).join(", ")}</p>
                    <p className="aside">{item.manufacturer}</p>
                    <p className="aside">For {item.diseases.map(({ name }) => name).join(", ")}</p>
                  </div>
                  <dl className="approvals">
                    {countries
                      .filter(({ code }) => item.approvals[code])
                      .map(({ code, name }) => (
                        <div key={code}>
                          <dt>{name}</dt>
                          <dd>{COUNTRY_APPROVAL[item.approvals[code]].replace(" in this country", "")}</dd>
                        </div>
                      ))}
                  </dl>
                </li>
              ))}
            </ul>
            <Pager
              total={total}
              limit={PAGE}
              offset={offset}
              onMove={(next) => {
                const moved = new URLSearchParams(params);
                moved.set("offset", next);
                setParams(moved);
                window.scrollTo(0, 0);
              }}
            />
            {items.length > 0 && (
              <p className="aside">
                “Approved” is what the named source said on the day it was checked, last on{" "}
                {formatDay(items.map((item) => item.last_verified).filter(Boolean).sort().at(-1))}. It does not mean that a
                pharmacy has the medicine.
              </p>
            )}
          </section>
        )}
      </Loaded>
    </Page>
  );
}
