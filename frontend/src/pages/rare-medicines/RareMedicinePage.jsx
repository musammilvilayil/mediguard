import { Link, useParams } from "react-router";

import Facts from "../../components/Facts.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Information from "../../components/Information.jsx";
import NotAdvice from "../../components/NotAdvice.jsx";
import Page from "../../components/Page.jsx";
import SourceNote from "../../components/SourceNote.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getRareMedicine } from "../../services/api.js";
import { COUNTRY_APPROVAL, formatDay, MARKETING, ORPHAN, SUPPLY, TRIALS } from "../../utils/text.js";
import { basicFacts } from "../medicine-search/MedicinePage.jsx";

export default function RareMedicinePage() {
  const { id } = useParams();
  const request = useRequest((signal) => getRareMedicine(id, signal), [id]);
  const medicine = request.data;
  return (
    <Page
      title={medicine?.medicine_name ?? "Rare disease-related medicine"}
      intro={medicine && [medicine.generic_name, medicine.dosage_form].filter(Boolean).join(", ")}
    >
      <Loaded request={request}>{(data) => <Details medicine={data} />}</Loaded>
      <p>
        <Link to="/medicines/rare">Back to rare disease-related medicines</Link>
      </p>
    </Page>
  );
}

function Details({ medicine }) {
  return (
    <>
      <section>
        <h2>The medicine</h2>
        <Facts
          rows={[
            ...basicFacts(medicine),
            ["Other brand names", medicine.other_brands],
            ["ATC code", medicine.atc_code],
          ]}
          known
        />
        {medicine.official_site && (
          <p>
            <a href={medicine.official_site} target="_blank" rel="noreferrer">
              Website of the manufacturer
            </a>
            . Most of these pages are written for the United States.
          </p>
        )}
        <SourceNote source={medicine.source} url={medicine.source_url} verified={medicine.last_verified} />
      </section>

      <section>
        <h2>Rare diseases it is linked with</h2>
        <ul className="tips">
          {medicine.diseases.map(({ name, orpha }) => (
            <li key={name}>
              {name}
              {orpha && (
                <>
                  {" "}
                  <a
                    href={`https://www.orpha.net/en/disease/detail/${orpha}`}
                    target="_blank"
                    rel="noreferrer"
                    aria-label={`${name} at Orphanet`}
                  >
                    ORPHA:{orpha}
                  </a>
                </>
              )}
            </li>
          ))}
        </ul>
        <SourceNote source={medicine.diseases_source} url={medicine.diseases_source_url} />
      </section>

      <section>
        <h2>India</h2>
        {medicine.india ? (
          <Country status={medicine.india} supply={medicine.india_supply} />
        ) : (
          <p>There is no record about India.</p>
        )}
      </section>

      <section>
        <h2>International</h2>
        {medicine.international.length === 0 && <p>There is no record about other countries.</p>}
        <div className="columns">
          {medicine.international.map((status) => (
            <div key={status.country_code} className="stack">
              <h3>{status.country_name}</h3>
              <Country
                status={status}
                supply={medicine.international_supply.find((s) => s.country_code === status.country_code)}
              />
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2>Clinical trials</h2>
        <Trials trials={medicine.trials} />
      </section>

      <section>
        <h2>Medical information</h2>
        <Information items={medicine.information} />
        <NotAdvice />
      </section>
    </>
  );
}

/** A selection: those with a site in India, and the newest of the others. */
function Trials({ trials }) {
  if (trials.length === 0) return <p>No trial that is going on is recorded for this medicine.</p>;
  return (
    <>
      <p>
        A selection of trials in which this medicine is given, sometimes only for comparison with another one. A trial
        does not mean that the medicine is approved or can be bought. Whether somebody can take part is decided by the doctors of the trial.
      </p>
      <ul className="hits">
        {trials.map((trial) => {
          const countries = trial.countries?.split("; ") ?? [];
          return (
            <li key={trial.trial_number}>
              <div>
                <h3>
                  <a href={trial.source_url} target="_blank" rel="noreferrer">
                    {trial.title}
                  </a>
                </h3>
                <p>{[TRIALS[trial.trial_status], trial.phase, trial.trial_number].filter(Boolean).join(", ")}</p>
                <p className="aside">
                  {countries.length > 6
                    ? `${countries.length} countries${countries.includes("India") ? ", with a site in India" : ""}`
                    : countries.join(", ")}
                </p>
                <p className="aside">{trial.sponsor}</p>
              </div>
            </li>
          );
        })}
      </ul>
      <SourceNote source={trials[0].source} url={trials[0].source?.url} verified={trials[0].last_verified} />
    </>
  );
}

/** Approval, orphan designation, marketing, distribution and stock are five different facts. */
function Country({ status, supply }) {
  return (
    <div className="country">
      <Facts
        rows={[
          ["Approval", COUNTRY_APPROVAL[status.approval_status]],
          ["Approved on", formatDay(status.approval_date)],
          ["Regulator", status.regulator],
          ["Orphan designation", ORPHAN[status.orphan_status]],
          ["Marketing", MARKETING[status.marketing_status]],
          ["Distribution", supply ? SUPPLY[supply.supply_status] : "Status unknown"],
          ["Pharmacy stock", "Not known. MediGuard has no live stock data"],
        ]}
      />
      <Facts
        known
        rows={[
          ["Name in this country", status.product_name],
          ["Manufacturer", status.manufacturer],
          ["Holder of the approval", status.authorisation_holder],
          ["Approval number", status.authorisation_number],
          ["Orphan designated on", formatDay(status.orphan_date)],
          ["Distributor or importer", supply?.distributor],
          ["About distribution", supply?.distribution_notes],
          ["How to obtain it", supply?.procurement],
          ["Remarks", status.remarks],
        ]}
      />
      {status.approved_indication && (
        <details>
          <summary>Approved use, as the source words it</summary>
          <p className="written">{status.approved_indication}</p>
        </details>
      )}
      {status.orphan_designation && (
        <details>
          <summary>What the orphan designation is for</summary>
          <p className="written">{status.orphan_designation}</p>
        </details>
      )}
      <SourceNote
        label="Approval source"
        source={status.source}
        url={status.official_url}
        verified={status.last_verified}
      />
      {supply && (
        <SourceNote
          label="Supply source"
          source={supply.source}
          url={supply.source_url}
          verified={supply.last_verified}
        />
      )}
      {supply?.patient_support_url && (
        <p>
          <a href={supply.patient_support_url} target="_blank" rel="noreferrer">
            Support for patients
          </a>
        </p>
      )}
    </div>
  );
}
