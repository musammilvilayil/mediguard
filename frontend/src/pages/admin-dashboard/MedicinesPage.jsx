import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import ConfirmButton from "../../components/ConfirmButton.jsx";
import Facts from "../../components/Facts.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import RecordForm from "../../components/RecordForm.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import * as api from "../../services/api.js";
import { count, formatDay } from "../../utils/text.js";
import { Ingredients } from "../medicine-search/MedicinePage.jsx";

const PAGE = 20;
const MEDICINE = [
  { name: "medicine_name", label: "Name on the package", required: true, maxLength: 150 },
  { name: "brand_name", label: "Brand name", maxLength: 150 },
  { name: "manufacturer", label: "Manufacturer", required: true, maxLength: 150, list: "manufacturers" },
  { name: "generic_name", label: "Generic name", maxLength: 150 },
  { name: "strength", label: "Strength", maxLength: 50 },
  { name: "dosage_form", label: "Form, such as tablet", maxLength: 50 },
  { name: "route", label: "Route, such as oral", maxLength: 50 },
  { name: "release_type", label: "Release, such as conventional", maxLength: 50 },
  { name: "therapeutic_category", label: "Therapeutic category", maxLength: 150 },
  { name: "source_id", label: "Source", pick: "source" },
  { name: "source_url", label: "Link to the source", type: "url", maxLength: 500, placeholder: "https://…" },
  { name: "source_reference", label: "Reference in the source", maxLength: 255 },
  {
    name: "ingredients",
    label: "Active ingredients",
    hint: "Left empty, they are taken from the generic name and strength.",
    parts: true,
  },
];
const BATCH = [
  { name: "batch_number", label: "Batch number", required: true, maxLength: 100 },
  { name: "manufacturing_date", label: "Manufactured", type: "date" },
  { name: "expiry_date", label: "Expires", type: "date" },
  { name: "reference_code", label: "Source or reference", maxLength: 150 },
];

export default function MedicinesPage() {
  const [params] = useSearchParams();
  const { query, field } = useSearch(params.get("q") ?? "");
  const makers = useRequest((signal) => api.getManufacturers({ limit: 100 }, signal), []);
  const [offset, setOffset] = useState(0);
  const [adding, setAdding] = useState(false);
  const [open, setOpen] = useState(null);
  useEffect(() => setOffset(0), [query]);
  const request = useRequest(
    (signal) => api.getMedicines({ q: query, limit: PAGE, offset }, signal),
    [query, offset],
  );

  return (
    <Page
      title="Medicines and batches"
      intro="Verification, scanner, search and prices all use these records. A mistake here gives wrong answers."
      actions={
        !adding && (
          <button type="button" onClick={() => setAdding(true)}>
            Add a medicine
          </button>
        )
      }
    >
      {/* Suggests the names that exist, so that no company is added twice by a typing error. */}
      <datalist id="manufacturers">
        {makers.data?.items.map(({ manufacturer_id: id, name }) => (
          <option key={id} value={name} />
        ))}
      </datalist>
      {adding && (
        <section className="editor">
          <h2>New medicine</h2>
          <RecordForm
            fields={MEDICINE}
            save={api.addMedicine}
            saveLabel="Add medicine"
            onCancel={() => setAdding(false)}
            onSaved={(medicine) => {
              setAdding(false);
              setOpen(medicine.medicine_id);
              request.reload();
            }}
          />
        </section>
      )}
      <div className="filters row" role="search">
        <FormField label="Name, manufacturer or batch" type="search" maxLength={100} {...field} />
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">No medicines fit this search.</p>
          ) : (
            <>
              <p role="status">{count(total, "medicine")}</p>
              <ul className="records">
                {items.map((medicine) => {
                  const shown = open === medicine.medicine_id;
                  return (
                    <li key={medicine.medicine_id}>
                      <h2>
                        <button
                          type="button"
                          className="record-toggle"
                          aria-expanded={shown}
                          onClick={() => setOpen(shown ? null : medicine.medicine_id)}
                        >
                          <span>{medicine.medicine_name}</span>
                          <span className="aside">{medicine.manufacturer}</span>
                          <span className="aside number">{count(medicine.batch_count, "batch", "batches")}</span>
                        </button>
                      </h2>
                      {shown && <Medicine medicine={medicine} onChanged={request.reload} />}
                    </li>
                  );
                })}
              </ul>
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

function Medicine({ medicine, onChanged }) {
  const id = medicine.medicine_id;
  const request = useRequest((signal) => api.getBatches(id, signal), [id]);
  const [editing, setEditing] = useState(null); // "medicine", "new", or a batch id
  const remove = useSubmit(async (action) => {
    await action();
    return true;
  });

  function changed() {
    setEditing(null);
    request.reload();
    onChanged();
  }

  return (
    <div className="record">
      {editing === "medicine" ? (
        <RecordForm
          fields={MEDICINE}
          start={medicine}
          save={(body) => api.changeMedicine(id, body)}
          saveLabel="Save medicine"
          onCancel={() => setEditing(null)}
          onSaved={changed}
        />
      ) : (
        <>
        <Facts
          rows={[
            ["Brand name", medicine.brand_name],
            ["Generic name", medicine.generic_name],
            ["Active ingredients", <Ingredients key="ingredients" items={medicine.ingredients} />],
            ["Strength", medicine.strength],
            ["Dosage form", medicine.dosage_form],
            ["Route", medicine.route],
            ["Release type", medicine.release_type],
            ["Therapeutic category", medicine.therapeutic_category],
            ["Source", medicine.source_name],
            ["Price comparison", medicine.comparable ? "Possible" : "Not possible, the formulation is not complete"],
          ]}
        />
        <div className="actions">
          <Link to={`/medicines/${id}`}>Public page</Link>
          <button type="button" className="quiet" onClick={() => setEditing("medicine")}>
            Edit medicine
          </button>
          {medicine.batch_count === 0 && (
            <ConfirmButton
              label="Delete medicine"
              question={`Delete ${medicine.medicine_name}? This cannot be undone.`}
              confirmLabel="Delete medicine"
              busy={remove.busy}
              onConfirm={async () => (await remove.submit(() => api.deleteMedicine(id))) && onChanged()}
            />
          )}
        </div>
        </>
      )}
      <ErrorNote error={remove.error} />
      <Loaded request={request}>
        {(batches) => (
          <>
            {batches.length > 0 && (
              <table className="stacking">
                <caption className="visually-hidden">Batches of {medicine.medicine_name}</caption>
                <thead>
                  <tr>
                    <th scope="col">Batch</th>
                    <th scope="col">Manufactured</th>
                    <th scope="col">Expires</th>
                    <th scope="col">Source</th>
                    <th scope="col">
                      <span className="visually-hidden">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {batches.map((batch) =>
                    editing === batch.batch_id ? (
                      <tr key={batch.batch_id}>
                        <td colSpan={5}>
                          <RecordForm
                            fields={BATCH}
                            start={batch}
                            save={(body) => api.changeBatch(batch.batch_id, body)}
                            saveLabel="Save batch"
                            onCancel={() => setEditing(null)}
                            onSaved={changed}
                          />
                        </td>
                      </tr>
                    ) : (
                      <tr key={batch.batch_id}>
                        <th scope="row">{batch.batch_number}</th>
                        <td data-label="Manufactured">{formatDay(batch.manufacturing_date) || "Not recorded"}</td>
                        <td data-label="Expires">{formatDay(batch.expiry_date) || "Not recorded"}</td>
                        <td data-label="Source">{batch.reference_code ?? "Not recorded"}</td>
                        <td>
                          <div className="actions">
                            <button type="button" className="quiet" onClick={() => setEditing(batch.batch_id)}>
                              Edit<span className="visually-hidden"> batch {batch.batch_number}</span>
                            </button>
                            <ConfirmButton
                              label="Delete"
                              question={`Delete batch ${batch.batch_number}?`}
                              confirmLabel="Delete batch"
                              busy={remove.busy}
                              onConfirm={async () =>
                                (await remove.submit(() => api.deleteBatch(batch.batch_id))) && changed()
                              }
                            />
                          </div>
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
            )}
            {editing === "new" ? (
              <RecordForm
                fields={BATCH}
                save={(body) => api.addBatch(id, body)}
                saveLabel="Add batch"
                onCancel={() => setEditing(null)}
                onSaved={changed}
              />
            ) : (
              <p>
                <button type="button" onClick={() => setEditing("new")}>
                  Add a batch
                </button>
              </p>
            )}
          </>
        )}
      </Loaded>
    </div>
  );
}
