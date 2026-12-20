import { useEffect, useLayoutEffect, useRef, ViewTransition } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { useAuth } from "../auth/AuthContext.jsx";
import Caught from "../components/Caught.jsx";
import Disclaimer from "../components/Disclaimer.jsx";
import { ROLES } from "../text.js";

const CHECK = ["/check", "Check a package", "Check"];
const STAFF_LINKS = [
  ["/suspicious", "Suspicious checks", "Suspicious"],
  ["/statistics", "Statistics"],
  ["/history", "My checks"],
];
// Without the start page and the check itself, which are always there. The first one gets a tab.
const LINKS = {
  CONSUMER: [["/history", "My checks"]],
  PHARMACIST: STAFF_LINKS,
  HEALTHCARE_PROFESSIONAL: STAFF_LINKS,
  ADMIN: [
    ["/admin/reports", "Reports"],
    ["/admin/checks", "Checks"],
    ["/admin/medicines", "Records"],
    ["/admin/users", "Users"],
    ["/statistics", "Statistics"],
    ["/admin/activity", "Activity"],
  ],
};

export default function AppLayout() {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const main = useRef(null);
  const sheet = useRef(null);
  const previous = useRef(pathname);

  // Before the new page is shown, so the move between pages starts from its top.
  useLayoutEffect(() => {
    if (previous.current !== pathname) window.scrollTo(0, 0);
  }, [pathname]);
  // A browser tells screen readers about a new page. Do the same here.
  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    sheet.current?.close();
    main.current?.focus({ preventScroll: true });
  }, [pathname]);

  function leave() {
    sheet.current?.close();
    signOut();
    navigate("/");
  }

  return (
    <>
      <a href="#main" className="skip-link">
        Skip to content
      </a>
      <header className={user ? "site-header signed-in" : "site-header"}>
        <div className="bar">
          <Link to="/" className="brand">
            MediGuard
          </Link>
          {user ? (
            <>
              <nav aria-label="Main">
                <Links links={[["/", "Start"], ...LINKS[user.role]]} />
              </nav>
              <div className="account">
                <Link to="/account" className="who-am-i" aria-label={`Your account, ${user.full_name}`}>
                  {user.full_name}
                  <span>{ROLES[user.role]}</span>
                </Link>
                <button type="button" className="quiet" onClick={leave}>
                  Sign out
                </button>
                <Link to={CHECK[0]} className="button main-action">
                  {CHECK[1]}
                </Link>
              </div>
            </>
          ) : (
            <div className="account">
              <NavLink to="/about" className="extra">
                About
              </NavLink>
              <NavLink to="/login">Sign in</NavLink>
              <Link to={CHECK[0]} className="button main-action">
                {CHECK[1]}
              </Link>
            </div>
          )}
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} className={user ? "signed-in" : undefined}>
        <ViewTransition key={pathname} default="none" enter="page-in" exit="page-out">
          <div>
            <Caught message="This page stopped working. Nothing was verified or changed.">
              <Outlet />
            </Caught>
          </div>
        </ViewTransition>
      </main>
      <footer className="site-footer">
        <div>
          <Disclaimer />
          <p>
            <Link to="/about">About MediGuard</Link>
          </p>
        </div>
      </footer>
      {user && (
        <>
          <nav className="tabs" aria-label="Main, short">
            <Tab to="/" icon="start" label="Start" />
            <Tab to={CHECK[0]} icon="check" label={CHECK[2]} />
            <Tab to={LINKS[user.role][0][0]} icon="list" label={LINKS[user.role][0][2] ?? LINKS[user.role][0][1]} />
            <button type="button" aria-haspopup="dialog" onClick={() => sheet.current.showModal()}>
              <Icon name="menu" />
              Menu
            </button>
          </nav>
          <dialog
            ref={sheet}
            className="sheet"
            aria-label="Menu"
            onClick={(event) => event.target === sheet.current && sheet.current.close()}
          >
            <p>
              <strong>{user.full_name}</strong>, {ROLES[user.role].toLowerCase()}
            </p>
            <Links links={[...LINKS[user.role], ["/account", "Your account"], ["/about", "About MediGuard"]]} />
            <div className="actions">
              <button type="button" onClick={() => sheet.current.close()}>
                Close menu
              </button>
              <button type="button" className="quiet" onClick={leave}>
                Sign out
              </button>
            </div>
          </dialog>
        </>
      )}
    </>
  );
}

function Links({ links }) {
  return (
    <ul>
      {links.map(([to, label]) => (
        <li key={to}>
          <NavLink to={to} end={to === "/"}>
            {label}
          </NavLink>
        </li>
      ))}
    </ul>
  );
}

function Tab({ to, icon, label }) {
  return (
    <NavLink to={to} end={to === "/"}>
      <Icon name={icon} />
      {label}
    </NavLink>
  );
}

const ICONS = {
  start: "M4 11 12 4l8 7v9h-5.5v-6h-5v6H4z",
  check: "M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 10h8M8 14h5",
  list: "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
  menu: "M4 7h16M4 12h16M4 17h16",
};

function Icon({ name }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}
