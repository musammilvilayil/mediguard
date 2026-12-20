import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Entrance from "../components/Entrance.jsx";
import { ErrorNote } from "../components/Feedback.jsx";
import FormField from "../components/FormField.jsx";
import { useSubmit } from "../hooks/useSubmit.js";

export default function LoginPage() {
  const { user, signIn, sessionEnded } = useAuth();
  const { state } = useLocation();
  const [email, setEmail] = useState(state?.email ?? "");
  const [password, setPassword] = useState("");
  const { submit, busy, error } = useSubmit(signIn);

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
        {state?.email && <p className="note">Your account is ready. Sign in to start.</p>}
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
          New here? <Link to="/register">Create an account</Link>
        </p>
      </form>
    </Entrance>
  );
}
