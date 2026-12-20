import { Navigate, Outlet, useLocation } from "react-router";

import Page from "../components/Page.jsx";
import { useAuth } from "./AuthContext.jsx";

/** Only decides which screens to show. The server checks the role again on every request. */
export default function RequireAuth({ roles }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (roles && !roles.includes(user.role)) {
    return (
      <Page title="This page is not for your account" narrow>
        <p>Your account does not have access to this page. An admin can change your role.</p>
      </Page>
    );
  }
  return <Outlet />;
}
