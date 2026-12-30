import { Link } from "react-router";

import { count, formatDay, formatMoney } from "../utils/text.js";
import { Ingredients } from "./Ingredients.jsx";
import Facts from "./Facts.jsx";
import SourceNote from "./SourceNote.jsx";

/**
 * Prices of one formulation. `mark` is what the product is called that the others are compared with,
 * `as` the level of the headings.
 */
export default function PriceComparison({ prices, mark, as: H = "h2" }) {
  return (
    <>
      {prices.explanation && <p className="empty">{prices.explanation}</p>}
      {!prices.explanation && <Suggested prices={prices} H={H} />}
      {prices.products.length > 0 && !prices.explanation && <Compared prices={prices} mark={mark} H={H} />}
      {prices.ceiling && <Ceiling ceiling={prices.ceiling} H={H} />}
      {prices.notes.length > 0 && (
        <section>
          <H>What these prices are</H>
          <ul className="tips">
            {prices.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

/** The two others with the lowest price for one unit. The price is the only reason they are here. */
function Suggested({ prices, H }) {
  const { suggestions, medicine_name: name } = prices;
  if (suggestions.length === 0) {
    return (
      <section>
        <H>Suggested medicines</H>
        <p className="empty">The records have no price of another real medicine with exactly this formulation.</p>
      </section>
    );
  }
  const one = suggestions.length === 1;
  const cheapest = suggestions.every(({ saving_per_unit: saving }) => saving !== null && Number(saving) <= 0);
  return (
    <section className="suggested">
      <H>{one ? "Suggested medicine" : `${suggestions.length} suggested medicines`}</H>
      <p>
        {cheapest
          ? `${name ?? "This medicine"} already has the lowest listed price. ${one ? "This comes" : "These come"} next.`
          : one
            ? "This has the lowest listed price."
            : "These have the lowest listed prices."}{" "}
        The ingredients, strength and form are the same. The price is the only reason for this choice, so ask a doctor or
        pharmacist before you change.
      </p>
      <ul>
        {suggestions.map((product) => (
          <Suggestion key={product.medicine_id} product={product} />
        ))}
      </ul>
    </section>
  );
}

function Suggestion({ product }) {
  const { price } = product;
  const unit = price.unit_name ?? "unit";
  const saving = product.saving_per_unit === null ? null : Number(product.saving_per_unit);
  return (
    <li>
      <strong className="suggested-name">
        <Link to={`/medicines/${product.medicine_id}`}>{product.medicine_name}</Link>
      </strong>
      <p className="aside">
        {product.manufacturer ?? "Manufacturer not known"}
        {product.is_demo && ". Demonstration data"}
      </p>
      <p className="suggested-price">
        {formatMoney(price.unit_price)} <span>per {unit}</span>
      </p>
      {saving !== null && (
        <p>
          {saving === 0 ? (
            "The same price"
          ) : (
            <>
              <strong>{formatMoney(Math.abs(saving))}</strong> {saving > 0 ? "less" : "more"} per {unit}
            </>
          )}
        </p>
      )}
      <p className="aside">
        MRP {formatMoney(price.mrp)}
        {price.pack_size && ` for ${price.pack_size}`}. {price.source.name}
        {(price.effective_date || price.last_verified) &&
          `, ${formatDay(price.effective_date ?? price.last_verified)}`}
      </p>
    </li>
  );
}

function Compared({ prices, mark, H }) {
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
        <Price name={mark} value={scanned?.price?.unit_price} unit={unit} missing="No price recorded" />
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
          <H>Price of one {unit}</H>
          <ol className="bars price-bars">
            {priced.map((product, index) => (
              <li key={index} data-scanned={product.is_scanned || undefined}>
                <span>
                  {product.medicine_name}
                  {product.is_scanned && <mark>{mark}</mark>}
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
        <H>Product details</H>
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
              <Product key={index} product={product} unit={unit} mark={mark} />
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

function Product({ product, unit, mark }) {
  const { price } = product;
  const name = product.medicine_id ? (
    <Link to={`/medicines/${product.medicine_id}`}>{product.medicine_name}</Link>
  ) : (
    product.medicine_name
  );
  return (
    <tr className={product.is_scanned ? "scanned" : undefined}>
      <th scope="row">
        {name} {product.is_scanned && <mark>{mark}</mark>}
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

function Ceiling({ ceiling, H }) {
  return (
    <section className="panel">
      <H>Government ceiling price</H>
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
