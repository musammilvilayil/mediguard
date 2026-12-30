import { Link, useParams } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import { Ingredients } from "../../components/Ingredients.jsx";
import Page from "../../components/Page.jsx";
import PriceComparison from "../../components/PriceComparison.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getPrices } from "../../services/api.js";

/** Prices of the same formulation as the package that was verified. */
export default function PricesPage() {
  const { id } = useParams();
  const request = useRequest((signal) => getPrices(id, signal), [id]);
  const data = request.data;
  return (
    <Page
      title="Compare Medicine Prices"
      intro={
        data?.formulation && (
          <>
            {data.medicine_name}: products with <Ingredients items={data.formulation.ingredients} />,{" "}
            {data.formulation.dosage_form.toLowerCase()}, {data.formulation.route.toLowerCase()},{" "}
            {data.formulation.release_type.toLowerCase()} release
          </>
        )
      }
    >
      <p>
        <Link to={`/checks/${id}`}>Back to the verification</Link>
      </p>
      <Loaded request={request}>{(prices) => <PriceComparison prices={prices} mark="Scanned medicine" />}</Loaded>
    </Page>
  );
}
