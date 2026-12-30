import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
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
import { addUser, changeUser, getUsers } from "../../services/api.js";
import { APPROVALS, count, formatMoment, ROLES } from "../../utils/text.js";

const PAGE = 20;
const ROLE_OPTIONS = Object.entries(ROLES);
const PERSON = [
  { name: "full_name", label: "Full name", required: true, maxLength: 100, autoComplete: "off" },
  { name: "phone", label: "Contact number", type: "tel", autoComplete: "off" },
];
const PROFESSION = [
  { name: "designation", label: "Designation", maxLength: 100 },
  { name: "organisation", label: "Hospital, clinic or organisation", maxLength: 150 },
  { name: "registration_number", label: "Professional registration number", maxLength: 60, autoComplete: "off" },
];
const NEW_ACCOUNT = [
  PERSON[0],
  { name: "email", label: "Email", type: "email", required: true, maxLength: 150, autoComplete: "off" },
  {
    name: "role",
    label: "Role",
    required: true,
    options: ROLE_OPTIONS.filter(([role]) => role !== "CONSUMER"),
  },
  {
    name: "password",
    label: "First password",
    hint: "At least 10 characters. Ask the person to change it.",
    type: "password",
    required: true,
    minLength: 10,
    maxLength: 128,
    autoComplete: "new-password",
  },
  PERSON[1],
  ...PROFESSION,
];

/** Consumers, healthcare professionals and admins: who they are and what they may do. */
export default function UsersPage() {
  const [params, setParams] = useSearchParams();
  const role = params.get("role") ?? "";
  const approval = params.get("approval") ?? "";
  const active = params.get("active") ?? "";
  const { query, field } = useSearch();
  const [adding, setAdding] = useState(false);
  const [open, setOpen] = useState(null);
  const [offset, setOffset] = useState(0);
  const [saved, setSaved] = useState("");
  useEffect(() => setOffset(0), [query, role, approval, active]);
  const request = useRequest(
    (signal) =>
      getUsers({ q: query, role, approval_status: approval, is_active: active, limit: PAGE, offset }, signal),
    [query, role, approval, active, offset],
  );
  function done(message) {
    setSaved(message);
    setAdding(false);
    request.reload();
  }
  const filter = (name, value) => ({
    value,
    onChange: (event) =>
      setParams(Object.entries({ role, approval, active, [name]: event.target.value }).filter(([, text]) => text)),
  });

  return (
    <Page
      title="Users"
      intro="People register themselves. A healthcare professional gets requests only after you approve the account."
      actions={
        !adding && (
          <button type="button" onClick={() => setAdding(true)}>
            Add an account
          </button>
        )
      }
    >
      {adding && (
        <section className="editor">
          <h2>New account</h2>
          <RecordForm
            fields={NEW_ACCOUNT}
            start={{ role: "HEALTHCARE_PROFESSIONAL" }}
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
        <FormField label="Role" as="select" {...filter("role", role)}>
          <option value="">Any role</option>
          <Options of={ROLE_OPTIONS} />
        </FormField>
        <FormField label="Approval" as="select" {...filter("approval", approval)}>
          <option value="">Any</option>
          <Options of={Object.entries(APPROVALS)} />
        </FormField>
        <FormField label="Account" as="select" {...filter("active", active)}>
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
              <ul className="records">
                {items.map((user) => {
                  const shown = open === user.user_id || user.approval_status === "PENDING";
                  return (
                    <li key={user.user_id}>
                      <h2>
                        <button
                          type="button"
                          className="record-toggle"
                          aria-expanded={shown}
                          onClick={() => setOpen(shown ? null : user.user_id)}
                        >
                          <span>{user.full_name}</span>
                          <span className="aside">{user.email}</span>
                          <span className="aside">
                            {!user.is_active
                              ? "Switched off"
                              : user.approval_status === "APPROVED"
                                ? ROLES[user.role]
                                : APPROVALS[user.approval_status]}
                          </span>
                        </button>
                      </h2>
                      {shown && <Account user={user} onSaved={done} />}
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

const Options = ({ of }) =>
  of.map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));

function Account({ user, onSaved }) {
  const mine = useAuth().user.user_id === user.user_id;
  const professional = user.role === "HEALTHCARE_PROFESSIONAL";
  const [editing, setEditing] = useState(false);
  const { submit, busy, error } = useSubmit(changeUser);
  const change = async (changes, message) => {
    if (await submit(user.user_id, changes)) onSaved(message);
  };
  const name = user.full_name;

  if (editing) {
    return (
      <div className="record">
        <RecordForm
          fields={[
            ...PERSON,
            ...(mine ? [] : [{ name: "role", label: "Role", required: true, options: ROLE_OPTIONS }]),
            ...(professional ? PROFESSION : []),
          ]}
          start={user}
          save={(body) => changeUser(user.user_id, body)}
          saveLabel="Save account"
          onCancel={() => setEditing(false)}
          onSaved={() => {
            setEditing(false);
            onSaved(`The account of ${name} was saved.`);
          }}
        />
      </div>
    );
  }
  return (
    <div className="record">
      <Facts
        rows={[
          ["Role", `${ROLES[user.role]}${mine ? " (you)" : ""}`],
          ["Joined", formatMoment(user.created_at)],
          ["Contact number", user.phone],
          ...(professional
            ? [
                ["Approval", APPROVALS[user.approval_status]],
                ["Designation", user.designation],
                ["Organisation", user.organisation],
                ["Registration number", user.registration_number],
              ]
            : []),
        ]}
      />
      {professional && user.approval_status === "PENDING" && (
        <p className="note">
          Check the registration number with the council that issued it before you approve this account.
        </p>
      )}
      <div className="actions">
        {professional && user.approval_status !== "APPROVED" && (
          <button
            type="button"
            disabled={busy}
            onClick={() => change({ approval_status: "APPROVED" }, `${name} can now review packages.`)}
          >
            Approve
          </button>
        )}
        {professional && user.approval_status !== "REJECTED" && (
          <ConfirmButton
            label={user.approval_status === "PENDING" ? "Reject" : "Withdraw approval"}
            question={`${name} will not be able to open requests. Go on?`}
            confirmLabel="Yes, do it"
            cancelLabel="No"
            busy={busy}
            onConfirm={() => change({ approval_status: "REJECTED" }, `${name} is not approved.`)}
          />
        )}
        <button type="button" className="quiet" onClick={() => setEditing(true)}>
          Edit<span className="visually-hidden"> the account of {name}</span>
        </button>
        {!mine &&
          (user.is_active ? (
            <ConfirmButton
              label="Switch off"
              question={`Switch off the account of ${name}?`}
              confirmLabel="Switch off"
              cancelLabel="Keep it on"
              busy={busy}
              onConfirm={() => change({ is_active: false }, `${name} can no longer sign in. Their data stays.`)}
            />
          ) : (
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={() => change({ is_active: true }, `${name} can sign in again.`)}
            >
              Switch on
            </button>
          ))}
      </div>
      <ErrorNote error={error} />
    </div>
  );
}
