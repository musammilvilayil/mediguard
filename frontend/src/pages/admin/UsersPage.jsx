import { useEffect, useState } from "react";

import { useAuth } from "../../auth/AuthContext.jsx";
import ConfirmButton from "../../components/ConfirmButton.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import RecordForm from "../../components/RecordForm.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { addUser, changeUser, getUsers } from "../../services/api.js";
import { count, formatMoment, ROLES, STAFF } from "../../text.js";

const PAGE = 20;
const NEW_ACCOUNT = [
  { name: "full_name", label: "Full name", required: true, maxLength: 100, autoComplete: "off" },
  { name: "email", label: "Email", type: "email", required: true, maxLength: 150, autoComplete: "off" },
  {
    name: "role",
    label: "Role",
    as: "select",
    children: STAFF.map((role) => (
      <option key={role} value={role}>
        {ROLES[role]}
      </option>
    )),
  },
  {
    name: "password",
    label: "First password",
    hint: "At least 10 characters. Ask the person to change it under “Your account”.",
    type: "password",
    required: true,
    minLength: 10,
    maxLength: 128,
    autoComplete: "new-password",
  },
];

export default function UsersPage() {
  const { user: me } = useAuth();
  const { query, field } = useSearch();
  const [role, setRole] = useState("");
  const [active, setActive] = useState("");
  const [adding, setAdding] = useState(false);
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState("");
  useEffect(() => setOffset(0), [query, role, active]);
  const request = useRequest(
    (signal) => getUsers({ q: query, role, is_active: active, limit: PAGE, offset }, signal),
    [query, role, active, offset],
  );
  function done(message) {
    setSaved(message);
    setAdding(false);
    request.reload();
  }

  return (
    <Page
      title="Users"
      intro="People who register are consumers. Give staff access only to people you know."
      actions={
        !adding && (
          <button type="button" onClick={() => setAdding(true)}>
            Add a staff account
          </button>
        )
      }
    >
      {adding && (
        <section className="editor">
          <h2>New staff account</h2>
          <RecordForm
            fields={NEW_ACCOUNT}
            start={{ role: STAFF[0] }}
            save={addUser}
            saveLabel="Add account"
            onCancel={() => setAdding(false)}
            onSaved={(user) => done(`${user.full_name} can now sign in as “${ROLES[user.role]}”.`)}
          />
        </section>
      )}
      <p role="status" className={saved ? "note" : "visually-hidden"}>
        {saved}
      </p>
      <div className="filters row" role="search">
        <FormField label="Name or email" type="search" maxLength={100} {...field} />
        <FormField label="Role" as="select" value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="">Any role</option>
          <RoleOptions />
        </FormField>
        <FormField label="Account" as="select" value={active} onChange={(event) => setActive(event.target.value)}>
          <option value="">On or off</option>
          <option value="true">Switched on</option>
          <option value="false">Switched off</option>
        </FormField>
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">No accounts fit this search.</p>
          ) : (
            <>
              <p>{count(total, "account")}</p>
              <table className="stacking">
                <caption className="visually-hidden">Accounts</caption>
                <thead>
                  <tr>
                    <th scope="col">Name</th>
                    <th scope="col">Email</th>
                    <th scope="col">Joined</th>
                    <th scope="col">Role</th>
                    <th scope="col">Account</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((user) => (
                    <tr key={user.user_id}>
                      <th scope="row">
                        {user.full_name}
                        {!user.is_active && <span className="aside">Switched off</span>}
                      </th>
                      <td>{user.email}</td>
                      <td data-label="Joined">{formatMoment(user.created_at)}</td>
                      <td>
                        {user.user_id === me.user_id ? (
                          <p>{ROLES[user.role]} (you)</p>
                        ) : (
                          <RoleForm
                            key={user.role}
                            user={user}
                            onSaved={(changed) =>
                              done(`${changed.full_name} now has the role “${ROLES[changed.role]}”.`)
                            }
                          />
                        )}
                      </td>
                      <td>
                        {user.user_id !== me.user_id && (
                          <Switch
                            user={user}
                            onSaved={(changed) =>
                              done(
                                changed.is_active
                                  ? `${changed.full_name} can sign in again.`
                                  : `${changed.full_name} can no longer sign in. Their checks stay.`,
                              )
                            }
                          />
                        )}
                      </td>
                    </tr>
                  ))}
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

function RoleForm({ user, onSaved }) {
  const [role, setRole] = useState(user.role);
  const { submit, busy, error } = useSubmit(changeUser);
  return (
    <form
      className="role-form"
      onSubmit={async (event) => {
        event.preventDefault();
        const changed = await submit(user.user_id, { role });
        if (changed) onSaved(changed);
      }}
    >
      <select aria-label={`Role of ${user.full_name}`} value={role} onChange={(event) => setRole(event.target.value)}>
        <RoleOptions />
      </select>
      {role !== user.role && (
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save role"}
        </button>
      )}
      <ErrorNote error={error} />
    </form>
  );
}

function Switch({ user, onSaved }) {
  const { submit, busy, error } = useSubmit(changeUser);
  const change = async () => {
    const changed = await submit(user.user_id, { is_active: !user.is_active });
    if (changed) onSaved(changed);
  };
  return (
    <>
      {user.is_active ? (
        <ConfirmButton
          label="Switch off"
          question={`Switch off the account of ${user.full_name}?`}
          confirmLabel="Switch off"
          cancelLabel="Keep it on"
          busy={busy}
          onConfirm={change}
        />
      ) : (
        <button type="button" className="quiet" disabled={busy} onClick={change}>
          Switch on<span className="visually-hidden"> the account of {user.full_name}</span>
        </button>
      )}
      <ErrorNote error={error} />
    </>
  );
}

function RoleOptions() {
  return Object.entries(ROLES).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}
