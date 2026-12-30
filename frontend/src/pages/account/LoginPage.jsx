import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { useAuth } from "../../context/AuthContext.jsx";
import Entrance from "../../components/Entrance.jsx";
import { ErrorNote } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import { useFeatures } from "../../hooks/useFeatures.js";
import { useSubmit } from "../../hooks/useSubmit.js";

export default function LoginPage() {
  const { user, signIn, sessionEnded } = useAuth();
  const { state } = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { submit, busy, error } = useSubmit(signIn);
  const { demo_accounts: demos } = useFeatures();

  if (user) return <Navigate to={state?.from ?? "/"} replace />;
  return (
    <Entrance title="Sign in">
      <form
        className="narrow-form"
        onSubmit={(event) => {
          event.preventDefault();
          submit(email, password);
        }}
      >
        {sessionEnded && <p className="note">Your session ended. Sign in again to go on.</p>}
        <FormField
          label="Email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
        />
        <FormField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(event) => setPassword(event.target.value)}
        />
        <ErrorNote error={error} />
        <button type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <p>
          New here?{" "}
          <Link to="/register" state={state}>
            Create an account
          </Link>
          . You can <Link to="/check">verify a medicine</Link> without one.
        </p>
      </form>
      {demos.length > 0 && (
        <section className="demo-accounts">
          <h2>Try a demo account</h2>
          <p>One click fills in the form. These accounts are only for trying things out.</p>
          <ul>
            {demos.map((demo) => (
              <li key={demo.email}>
                <button
                  type="button"
                  className="quiet"
                  aria-pressed={email === demo.email}
                  onClick={() => {
                    setEmail(demo.email);
                    setPassword(demo.password);
                  }}
                >
                  {demo.name}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </Entrance>
  );
}
