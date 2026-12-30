import { useState } from "react";

import { useAuth } from "../../context/AuthContext.jsx";
import { ErrorNote } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import { useSubmit } from "../../hooks/useSubmit.js";
import { changePassword, changeProfile } from "../../services/api.js";
import { ROLES } from "../../utils/text.js";

export default function AccountPage() {
  const { user } = useAuth();
  return (
    <Page title="Your account" intro={`${user.email}, ${ROLES[user.role].toLowerCase()}`}>
      <div className="columns">
        <NameForm user={user} />
        <PasswordForm />
      </div>
    </Page>
  );
}

function NameForm({ user }) {
  const { setUser } = useAuth();
  const [name, setName] = useState(user.full_name);
  const [phone, setPhone] = useState(user.phone ?? "");
  const [saved, setSaved] = useState(false);
  const { submit, busy, error } = useSubmit(changeProfile);
  return (
    <section>
      <h2>Your details</h2>
      <form
        className="narrow-form"
        onSubmit={async (event) => {
          event.preventDefault();
          const changed = await submit({ full_name: name, phone: phone.trim() || null });
          if (!changed) return;
          setUser(changed);
          setSaved(true);
        }}
      >
        <FormField
          label="Full name"
          hint="Admins see it, and the professional who gets one of your requests."
          autoComplete="name"
          required
          maxLength={100}
          value={name}
          error={error?.fields.full_name}
          onChange={(event) => {
            setName(event.target.value);
            setSaved(false);
          }}
        />
        <FormField
          label="Contact number (optional)"
          type="tel"
          autoComplete="tel"
          value={phone}
          error={error?.fields.phone}
          onChange={(event) => {
            setPhone(event.target.value);
            setSaved(false);
          }}
        />
        {error && Object.keys(error.fields).length === 0 && <ErrorNote error={error} />}
        <Saved shown={saved}>Your details were changed.</Saved>
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save details"}
        </button>
      </form>
    </section>
  );
}

function PasswordForm() {
  const empty = { current_password: "", new_password: "" };
  const [form, setForm] = useState(empty);
  const [saved, setSaved] = useState(false);
  const { submit, busy, error } = useSubmit(async (body) => {
    await changePassword(body);
    return true;
  });
  const field = (name) => ({
    name,
    type: "password",
    required: true,
    maxLength: 128,
    value: form[name],
    error: error?.fields[name],
    onChange: (event) => {
      setForm({ ...form, [name]: event.target.value });
      setSaved(false);
    },
  });
  return (
    <section>
      <h2>Your password</h2>
      <form
        className="narrow-form"
        onSubmit={async (event) => {
          event.preventDefault();
          if (!(await submit(form))) return;
          setForm(empty);
          setSaved(true);
        }}
      >
        <FormField label="Current password" autoComplete="current-password" {...field("current_password")} />
        <FormField
          label="New password"
          hint="At least 10 characters."
          autoComplete="new-password"
          minLength={10}
          {...field("new_password")}
        />
        {error && Object.keys(error.fields).length === 0 && <ErrorNote error={error} />}
        <Saved shown={saved}>Your password was changed.</Saved>
        <button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Change password"}
        </button>
      </form>
    </section>
  );
}

function Saved({ shown, children }) {
  return (
    <p role="status" className={shown ? "note" : "visually-hidden"}>
      {shown && children}
    </p>
  );
}
