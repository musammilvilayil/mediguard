import { useCallback, useState } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import Entrance from "../../components/Entrance.jsx";
import { ErrorNote } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import { useSubmit } from "../../hooks/useSubmit.js";

const EMPTY = {
  full_name: "",
  email: "",
  password: "",
  phone: "",
  designation: "",
  organisation: "",
  registration_number: "",
};
const PROFESSIONAL = ["designation", "organisation", "registration_number"];

export default function RegisterPage() {
  const { user, signUp } = useAuth();
  const { state } = useLocation();
  const [professional, setProfessional] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const { submit, busy, error } = useSubmit(
    useCallback(
      (values, asProfessional) => {
        const { phone, ...rest } = values;
        const body = Object.fromEntries(
          Object.entries(rest).filter(([name]) => asProfessional || !PROFESSIONAL.includes(name)),
        );
        return signUp({ ...body, phone: phone.trim() || null }, asProfessional);
      },
      [signUp],
    ),
  );
  const field = (name) => ({
    name,
    value: form[name],
    onChange: (event) => setForm({ ...form, [name]: event.target.value }),
    error: error?.fields[name],
  });
  const forReview = state?.from?.startsWith?.("/request-review/");

  if (user) return <Navigate to={state?.from ?? "/"} replace />;
  return (
    <Entrance
      title="Create an account"
      intro={
        forReview
          ? "Your package is saved. Your request is sent as soon as you have an account."
          : "You only need one to ask for an expert review. Everything else works without it."
      }
    >
      <form
        className="narrow-form"
        onSubmit={(event) => {
          event.preventDefault();
          submit(form, professional);
        }}
      >
        {!forReview && (
          <fieldset className="choice">
            <legend className="visually-hidden">Who the account is for</legend>
            {[
              [false, "Consumer"],
              [true, "Healthcare professional"],
            ].map(([value, label]) => (
              <label key={label}>
                <input
                  type="radio"
                  name="kind"
                  checked={professional === value}
                  onChange={() => setProfessional(value)}
                />
                {label}
              </label>
            ))}
          </fieldset>
        )}
        {professional && (
          <p className="note">An admin checks these details first. After that you can review packages.</p>
        )}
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
        <FormField label="Contact number (optional)" type="tel" autoComplete="tel" {...field("phone")} />
        {professional && (
          <>
            <FormField
              label="Designation"
              hint="Such as physician or drug inspector. The person who asked sees it with your answer."
              autoComplete="organization-title"
              required
              maxLength={100}
              {...field("designation")}
            />
            <FormField
              label="Hospital, clinic or organisation"
              autoComplete="organization"
              required
              maxLength={150}
              {...field("organisation")}
            />
            <FormField
              label="Professional registration number"
              required
              maxLength={50}
              autoComplete="off"
              {...field("registration_number")}
            />
          </>
        )}
        {error && Object.keys(error.fields).length === 0 && <ErrorNote error={error} />}
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : forReview ? "Create account and send request" : "Create account"}
        </button>
        <p>
          Already registered?{" "}
          <Link to="/login" state={state}>
            Sign in
          </Link>
        </p>
      </form>
    </Entrance>
  );
}
