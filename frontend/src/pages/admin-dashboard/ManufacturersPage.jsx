import { useEffect, useState } from "react";
import { Link } from "react-router";

import ConfirmButton from "../../components/ConfirmButton.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import RecordForm from "../../components/RecordForm.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import * as api from "../../services/api.js";
import { count } from "../../utils/text.js";

const PAGE = 20;
const MANUFACTURER = [
  { name: "name", label: "Name", required: true, maxLength: 150 },
  { name: "country", label: "Country", maxLength: 80 },
  { name: "address", label: "Address", maxLength: 300 },
];

export default function ManufacturersPage() {
  const { query, field } = useSearch();
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState(null); // "new" or an id
  useEffect(() => setOffset(0), [query]);
  const request = useRequest(
    (signal) => api.getManufacturers({ q: query, limit: PAGE, offset }, signal),
    [query, offset],
  );
  const remove = useSubmit(async (id) => {
    await api.deleteManufacturer(id);
    return true;
  });
  const saved = () => {
    setEditing(null);
    request.reload();
  };

  return (
    <Page
      title="Manufacturers"
      intro="A change to a name here applies to every medicine of that company."
      actions={
        editing !== "new" && (
          <button type="button" onClick={() => setEditing("new")}>
            Add a manufacturer
          </button>
        )
      }
    >
      {editing === "new" && (
        <section className="editor">
          <h2>New manufacturer</h2>
          <RecordForm
            fields={MANUFACTURER}
            save={api.addManufacturer}
            saveLabel="Add manufacturer"
            onCancel={() => setEditing(null)}
            onSaved={saved}
          />
        </section>
      )}
      <div className="filters row" role="search">
        <FormField label="Name or country" type="search" maxLength={100} {...field} />
      </div>
      <ErrorNote error={remove.error} />
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">No manufacturers fit this search.</p>
          ) : (
            <>
              <p role="status">{count(total, "manufacturer")}</p>
              <table className="stacking">
                <caption className="visually-hidden">Manufacturers</caption>
                <thead>
                  <tr>
                    <th scope="col">Name</th>
                    <th scope="col">Country</th>
                    <th scope="col">Medicines</th>
                    <th scope="col">
                      <span className="visually-hidden">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((maker) =>
                    editing === maker.manufacturer_id ? (
                      <tr key={maker.manufacturer_id}>
                        <td colSpan={4}>
                          <RecordForm
                            fields={MANUFACTURER}
                            start={maker}
                            save={(body) => api.changeManufacturer(maker.manufacturer_id, body)}
                            saveLabel="Save manufacturer"
                            onCancel={() => setEditing(null)}
                            onSaved={saved}
                          />
                        </td>
                      </tr>
                    ) : (
                      <tr key={maker.manufacturer_id}>
                        <th scope="row">{maker.name}</th>
                        <td data-label="Country">
                          <div>
                            {maker.country ?? "Not recorded"}
                            {maker.address && <span className="aside">{maker.address}</span>}
                          </div>
                        </td>
                        <td data-label="Medicines">
                          {maker.medicine_count === 0 ? (
                            "None"
                          ) : (
                            <Link to={`/admin/medicines?${new URLSearchParams({ q: maker.name })}`}>
                              {count(maker.medicine_count, "medicine")}
                            </Link>
                          )}
                        </td>
                        <td>
                          <div className="actions">
                            <button type="button" className="quiet" onClick={() => setEditing(maker.manufacturer_id)}>
                              Edit<span className="visually-hidden"> {maker.name}</span>
                            </button>
                            {maker.medicine_count === 0 && (
                              <ConfirmButton
                                label="Delete"
                                question={`Delete ${maker.name}? This cannot be undone.`}
                                confirmLabel="Delete manufacturer"
                                busy={remove.busy}
                                onConfirm={async () =>
                                  (await remove.submit(maker.manufacturer_id)) && request.reload()
                                }
                              />
                            )}
                          </div>
                        </td>
                      </tr>
                    ),
                  )}
                </tbody>
              </table>
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}
