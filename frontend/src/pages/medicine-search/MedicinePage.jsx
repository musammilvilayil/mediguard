import { Link, useParams } from "react-router";

import Facts from "../../components/Facts.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Information from "../../components/Information.jsx";
import { Ingredients } from "../../components/Ingredients.jsx";
import NotAdvice from "../../components/NotAdvice.jsx";
import Page from "../../components/Page.jsx";
import PriceComparison from "../../components/PriceComparison.jsx";
import SourceNote from "../../components/SourceNote.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getMedicinePage, getMedicinePrices } from "../../services/api.js";
import { count, formatDay } from "../../utils/text.js";

export const basicFacts = (medicine) => [
  ["Medicine name", medicine.medicine_name],
  ["Brand name", medicine.brand_name],
  ["Generic name", medicine.generic_name],
  ["Active ingredients", <Ingredients key="ingredients" items={medicine.ingredients} />],
  ["Strength", medicine.strength],
  ["Dosage form", medicine.dosage_form],
  ["Route", medicine.route],
  ["Release type", medicine.release_type],
  ["Therapeutic category", medicine.therapeutic_category],
  ["Manufacturer", medicine.manufacturer],
  [
    "Manufacturer address",
    [medicine.manufacturer_address, medicine.manufacturer_country].filter(Boolean).join(", "),
  ],
];

export default function MedicinePage() {
  const { id } = useParams();
  const request = useRequest((signal) => getMedicinePage(id, signal), [id]);
  const medicine = request.data;
  return (
    <Page
      title={medicine?.medicine_name ?? "Medicine"}
      intro={medicine && [medicine.generic_name, medicine.strength, medicine.dosage_form].filter(Boolean).join(", ")}
    >
      <Loaded request={request}>{(data) => <Details medicine={data} />}</Loaded>
      <p>
        <Link to="/medicines">Search for another medicine</Link>
      </p>
    </Page>
  );
}

/** The same formulation from other companies, with the two lowest prices first. */
function Prices({ id }) {
  const request = useRequest((signal) => getMedicinePrices(id, signal), [id]);
  return (
    <section className="medicine-prices">
      <h2>Price comparison</h2>
      <Loaded request={request}>
        {(prices) => <PriceComparison prices={prices} mark="Your choice" as="h3" />}
      </Loaded>
    </section>
  );
}

function Details({ medicine }) {
  return (
    <>
      {medicine.is_demo && (
        <p className="note">
          <strong>Demonstration data.</strong> This medicine is made up for trying MediGuard. It does not exist.
        </p>
      )}
      <section>
        <h2>Basic information</h2>
        <Facts rows={basicFacts(medicine)} />
      </section>
      <Prices id={medicine.medicine_id} />
      <section>
        <h2>Medical information</h2>
        <Information items={medicine.information} />
        <NotAdvice />
      </section>
      <section>
        <h2>Product information</h2>
        <Facts
          rows={[
            [
              "Package sizes",
              medicine.package_sizes.map(({ pack_size: size }) => size).join(", "),
            ],
            [
              "Same formulation",
              medicine.same_formulation > 0
                ? `${count(medicine.same_formulation, "other product")} in the records with the same ingredients, strength and form`
                : "No other product in the records",
            ],
            ["Reference", medicine.source_reference],
          ]}
        />
        {medicine.other_strengths.length > 0 && (
          <div>
            <h3>Other strengths</h3>
            <ul className="tips">
              {medicine.other_strengths.map((other) => (
                <li key={other.medicine_id}>
                  <Link to={`/medicines/${other.medicine_id}`}>{other.medicine_name}</Link>,{" "}
                  {[other.strength, other.manufacturer].filter(Boolean).join(", ")}
                </li>
              ))}
            </ul>
          </div>
        )}
        {medicine.is_rare && (
          <p>
            <Link to={`/medicines/rare/${medicine.medicine_id}`}>Approval and supply by country</Link>, from the rare
            disease section.
          </p>
        )}
      </section>
      <section>
        <h2>Source</h2>
        <SourceNote
          label="Information source"
          source={medicine.source}
          url={medicine.source_url}
          verified={medicine.last_verified}
        />
        {medicine.updated_at && (
          <p className="aside">Last updated in MediGuard on {formatDay(medicine.updated_at.slice(0, 10))}.</p>
        )}
      </section>
    </>
  );
}
