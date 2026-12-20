import { useCallback, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Entrance from "../components/Entrance.jsx";
import { ErrorNote } from "../components/Feedback.jsx";
import FormField from "../components/FormField.jsx";
import { useSubmit } from "../hooks/useSubmit.js";
import { register } from "../services/api.js";

export default function RegisterPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", phone: "" });
  const { submit, busy, error } = useSubmit(
    useCallback(
      async (values) => {
        const account = await register({ ...values, phone: values.phone.trim() || null });
        navigate("/login", { state: { email: account.email } });
      },
      [navigate],
    ),
  );
  const field = (name) => ({
    name,
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
    error: error?.fields[name],
  });

  if (user) return <Navigate to="/" replace />;
  return (
    <Entrance
      title="Create an account"
      intro="You can check packages without one. An account keeps all your checks in one list."
    >
      <form
        className="narrow-form"
        onSubmit={(event) => {
          event.preventDefault();
          submit(form);
        }}
      >
        <FormField label="Full name" autoComplete="name" required maxLength={100} {...field("full_name")} />
        <FormField
          label="Email"
          type="email"
          autoComplete="username"
          required
          maxLength={150}
          {...field("email")}
        />
        <FormField
          label="Password"
          hint="At least 10 characters."
          type="password"
          autoComplete="new-password"
          required
          minLength={10}
          maxLength={128}
          {...field("password")}
        />
        <FormField label="Phone (optional)" type="tel" autoComplete="tel" {...field("phone")} />
        {error && Object.keys(error.fields).length === 0 && <ErrorNote error={error} />}
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create account"}
        </button>
        <p>
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </form>
    </Entrance>
  );
}
