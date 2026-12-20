import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Disclaimer from "../components/Disclaimer.jsx";
import { Loading } from "../components/Feedback.jsx";
import { ROLES } from "../text.js";

const STAFF_LINKS = [
  ["/check", "Check a package"],
  ["/history", "My checks"],
  ["/suspicious", "Suspicious checks"],
  ["/statistics", "Statistics"],
];
const LINKS = {
  CONSUMER: [
    ["/check", "Check a package"],
    ["/history", "My checks"],
  ],
  PHARMACIST: STAFF_LINKS,
  HEALTHCARE_PROFESSIONAL: STAFF_LINKS,
  ADMIN: [
    ["/check", "Check a package"],
    ["/admin/checks", "All checks"],
    ["/admin/reports", "Reports"],
    ["/admin/medicines", "Medicines"],
    ["/admin/users", "Users"],
    ["/statistics", "Statistics"],
  ],
};

export default function AppLayout() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const main = useRef(null);
  const previous = useRef(pathname);

  // A browser moves to the top and tells screen readers about a new page. Do the same here.
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    setOpen(false);
    window.scrollTo(0, 0);
    main.current?.focus({ preventScroll: true });
  }, [pathname]);

  function leave() {
    signOut();
    navigate("/");
  }

  return (
    <>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <header className="site-header">
        <div className="bar">
          <Link to="/" className="brand">
            MediGuard
          </Link>
          <button
            type="button"
            className="menu-button"
            aria-expanded={open}
            aria-controls="site-menu"
            onClick={() => setOpen(!open)}
          >
            {open ? "Close menu" : "Menu"}
          </button>
          <div id="site-menu" className="menu" data-open={open}>
            <nav aria-label="Main">
              <ul>
                {(user ? LINKS[user.role] : [["/about", "About"]]).map(([to, label]) => (
                  <li key={to}>
                    <NavLink to={to}>{label}</NavLink>
                  </li>
                ))}
              </ul>
            </nav>
            {user ? (
              <div className="account">
                <p>
                  {user.full_name}
                  <span>{ROLES[user.role]}</span>
                </p>
                <button type="button" className="quiet" onClick={leave}>
                  Sign out
                </button>
              </div>
            ) : (
              <div className="account">
                <NavLink to="/login">Sign in</NavLink>
                <Link to="/register" className="button">
                  Create account
                </Link>
              </div>
            )}
          </div>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1}>
        <Suspense fallback={<Loading>Loading this page…</Loading>}>
          <Outlet />
        </Suspense>
      </main>
      <footer className="site-footer">
        <Disclaimer />
        <p>
          <Link to="/about">About MediGuard</Link>
        </p>
      </footer>
    </>
  );
}
