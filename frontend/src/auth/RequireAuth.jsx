import { Navigate, Outlet, useLocation } from "react-router";

import Page from "../components/Page.jsx";
import { useAuth } from "./AuthContext.jsx";

/** Only decides which screens to show. The server checks the role again on every request. */
export default function RequireAuth({ roles }) {
  const { user, role } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (roles && !roles.includes(role)) {
    return (
      <Page title="This page is not for your account" narrow>
        <p>
          {user.approval_status === "PENDING"
            ? "An admin still has to approve your account. You will get a notification."
            : "Your account does not have access to this page. An admin can change your role."}
        </p>
      </Page>
    );
  }
  return <Outlet />;
}
