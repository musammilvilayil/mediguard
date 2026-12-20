import { useEffect, useState } from "react";

import { useAuth } from "../../auth/AuthContext.jsx";
import { ErrorNote, Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { useSearch } from "../../hooks/useSearch.js";
import { useSubmit } from "../../hooks/useSubmit.js";
import { changeRole, getUsers } from "../../services/api.js";
import { count, formatMoment, ROLES } from "../../text.js";

const PAGE = 20;

export default function UsersPage() {
  const { user: me } = useAuth();
  const { query, field } = useSearch();
  const [role, setRole] = useState("");
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState(null);
  useEffect(() => setOffset(0), [query, role]);
  const request = useRequest(
    (signal) => getUsers({ q: query, role, limit: PAGE, offset }, signal),
    [query, role, offset],
  );

  return (
    <Page title="Users" intro="New accounts start as consumers. Give staff access only to people you know.">
      <div className="filters row" role="search">
        <FormField label="Name or email" type="search" maxLength={100} {...field} />
        <FormField label="Role" as="select" value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="">Any role</option>
          <RoleOptions />
        </FormField>
      </div>
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">No accounts fit this search.</p>
          ) : (
            <>
              <p role="status">
                {count(total, "account")}
                {saved && `. ${saved.full_name} now has the role “${ROLES[saved.role]}”.`}
              </p>
              <table className="stacking">
                <caption className="visually-hidden">Accounts</caption>
                <thead>
                  <tr>
                    <th scope="col">Name</th>
                    <th scope="col">Email</th>
                    <th scope="col">Joined</th>
                    <th scope="col">Role</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((user) => (
                    <tr key={user.user_id}>
                      <th scope="row">{user.full_name}</th>
                      <td>{user.email}</td>
                      <td data-label="Joined">{formatMoment(user.created_at)}</td>
                      <td>
                        {user.user_id === me.user_id ? (
                          <p>{ROLES[user.role]} (you)</p>
                        ) : (
                          <RoleForm
                            key={user.role}
                            user={user}
                            onSaved={(changed) => {
                              setSaved(changed);
                              request.reload();
                            }}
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
  const { submit, busy, error } = useSubmit(changeRole);
  return (
    <form
      className="role-form"
      onSubmit={async (event) => {
        event.preventDefault();
        const changed = await submit(user.user_id, role);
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

function RoleOptions() {
  return Object.entries(ROLES).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}
