import { Link, useParams } from "react-router";

import Facts from "../../components/Facts.jsx";
import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import SourceNote from "../../components/SourceNote.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getPrices } from "../../services/api.js";
import { count, formatDay, formatMoney } from "../../utils/text.js";
import { Ingredients } from "../medicine-search/MedicinePage.jsx";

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
      <Loaded request={request}>
        {(prices) => (
          <>
            {prices.explanation && <p className="empty">{prices.explanation}</p>}
            {prices.products.length > 0 && <Compared prices={prices} />}
            {prices.ceiling && <Ceiling ceiling={prices.ceiling} />}
            {prices.notes.length > 0 && (
              <section>
                <h2>What these prices are</h2>
                <ul className="tips">
                  {prices.notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Compared({ prices }) {
  const { products, more } = prices;
  const scanned = products.find((product) => product.is_scanned);
  const unit = products.find((product) => product.price?.unit_name)?.price.unit_name ?? "unit";
  const priced = products
    .filter((product) => product.price?.unit_price)
    .sort((a, b) => a.price.unit_price - b.price.unit_price);
  const highest = Math.max(...priced.map((product) => Number(product.price.unit_price)));
  const others = products.length - (scanned ? 1 : 0);
  return (
    <>
      <dl className="price-facts">
        <Price name="Scanned medicine" value={scanned?.price?.unit_price} unit={unit} missing="No price recorded" />
        <Price name="Lowest listed price" value={prices.lowest_unit_price} unit={unit} />
        <Price name="Highest listed price" value={prices.highest_unit_price} unit={unit} />
        <div>
          <dt>Potential savings</dt>
          <dd>
            {prices.savings_per_pack === null ? (
              <span className="aside">Cannot be worked out</span>
            ) : Number(prices.savings_per_pack) === 0 ? (
              <>
                None<span>it has the lowest price here</span>
              </>
            ) : (
              <>
                {formatMoney(prices.savings_per_pack)}
                <span>for a pack of {scanned.price.pack_size ?? "the same size"}</span>
              </>
            )}
          </dd>
        </div>
      </dl>
      {priced.length > 1 && (
        <section>
          <h2>Price of one {unit}</h2>
          <ol className="bars price-bars">
            {priced.map((product, index) => (
              <li key={index} data-scanned={product.is_scanned || undefined}>
                <span>
                  {product.medicine_name}
                  {product.is_scanned && <mark>Scanned Medicine</mark>}
                </span>
                <span className="number">{formatMoney(product.price.unit_price)}</span>
                <span className="track">
                  <span style={{ inlineSize: `${(100 * product.price.unit_price) / highest}%` }} />
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
      <section>
        <h2>Product details</h2>
        <p>
          {others === 0
            ? "No other product with exactly this formulation is in the records."
            : `${count(others, "other product has", "other products have")} exactly this formulation.`}
          {more > 0 && ` ${count(more, "more is", "more are")} in the records and not shown.`}
        </p>
        <table className="stacking">
          <caption className="visually-hidden">Products with the same formulation</caption>
          <thead>
            <tr>
              <th scope="col">Medicine</th>
              <th scope="col">Composition</th>
              <th scope="col">Pack</th>
              <th scope="col" className="number">
                MRP
              </th>
              <th scope="col" className="number">
                Per {unit}
              </th>
              <th scope="col">Price source</th>
            </tr>
          </thead>
          <tbody>
            {products.map((product, index) => (
              <Product key={index} product={product} unit={unit} />
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}

function Price({ name, value, unit, missing = "Not known" }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>
        {value ? (
          <>
            {formatMoney(value)}
            <span>per {unit}</span>
          </>
        ) : (
          <span className="aside">{missing}</span>
        )}
      </dd>
    </div>
  );
}

function Product({ product, unit }) {
  const { price } = product;
  const name = product.medicine_id ? (
    <Link to={`/medicines/${product.medicine_id}`}>{product.medicine_name}</Link>
  ) : (
    product.medicine_name
  );
  return (
    <tr className={product.is_scanned ? "scanned" : undefined}>
      <th scope="row">
        {name} {product.is_scanned && <mark>Scanned Medicine</mark>}
        <span className="aside">
          {[product.generic_name, product.manufacturer ?? "Manufacturer not known"].filter(Boolean).join(", ")}
          {product.is_demo && ". Demonstration data"}
        </span>
      </th>
      <td data-label="Composition">
        <Ingredients items={product.composition} />
        <span className="aside">{product.dosage_form}</span>
      </td>
      {price ? (
        <>
          <td data-label="Pack">{price.pack_size ?? "Not recorded"}</td>
          <td data-label="MRP" className="number">
            {formatMoney(price.mrp)}
          </td>
          <td data-label={`Per ${unit}`} className="number">
            {price.unit_price ? formatMoney(price.unit_price) : "Not known"}
          </td>
          <td data-label="Price source">
            {price.source_url ? (
              <a href={price.source_url} target="_blank" rel="noreferrer">
                {price.source.name}
              </a>
            ) : (
              price.source.name
            )}
            <span className="aside">
              {price.effective_date || price.last_verified
                ? `Last updated ${formatDay(price.effective_date ?? price.last_verified)}`
                : "Date not recorded"}
            </span>
          </td>
        </>
      ) : (
        <td colSpan={4} className="aside">
          No price is recorded for this product.
        </td>
      )}
    </tr>
  );
}

function Ceiling({ ceiling }) {
  return (
    <section className="panel">
      <h2>Government ceiling price</h2>
      <p>
        This is the legal limit for one {ceiling.unit_name ?? "unit"} of this formulation, before tax. It is not a price
        that a shop asks, so it is not part of the comparison above.
      </p>
      <Facts
        rows={[
          [`Limit for one ${ceiling.unit_name ?? "unit"}`, formatMoney(ceiling.amount)],
          ["In force since", formatDay(ceiling.effective_date)],
        ]}
      />
      <SourceNote source={ceiling.source} url={ceiling.source_url} />
    </section>
  );
}
