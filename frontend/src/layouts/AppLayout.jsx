import { useEffect, useLayoutEffect, useRef, ViewTransition } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { useAuth } from "../context/AuthContext.jsx";
import Caught from "../components/Caught.jsx";
import Disclaimer from "../components/Disclaimer.jsx";
import { useUnread } from "../hooks/useUnread.js";
import { ROLES } from "../utils/text.js";
import { AdminLinks } from "./AdminLayout.jsx";
import { OWN, sideOf, TOOLS } from "./sections.js";

export default function AppLayout() {
  const { user, role, signOut } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const main = useRef(null);
  const sheet = useRef(null);
  const previous = useRef(pathname);
  const unread = useUnread(user, pathname);
  const own = user ? OWN[role] : [];
  const side = sideOf(pathname, Boolean(user));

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
      <header className="site-header" data-side={side}>
        <div className="bar">
          <Link to="/" className="brand">
            MediGuard
          </Link>
          <nav aria-label="Main">
            <Links
              links={[...(user ? [["/", "Dashboard"]] : []), ...TOOLS, ...own, ...(user ? [] : [["/about", "About"]])]}
            />
          </nav>
          <div className="account">
            {user ? (
              <>
                <NavLink to="/notifications" className="bell" aria-label={bellLabel(unread)}>
                  <Icon name="bell" />
                  {unread > 0 && <span>{unread > 99 ? "99+" : unread}</span>}
                </NavLink>
                <Link to="/account" className="who-am-i" aria-label={`Your account, ${user.full_name}`}>
                  {user.full_name}
                  <span>{ROLES[user.role]}</span>
                </Link>
                <button type="button" className="quiet" onClick={leave}>
                  Sign out
                </button>
              </>
            ) : (
              <NavLink to="/login">Sign in</NavLink>
            )}
          </div>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} data-side={side}>
        {/* The administration keeps its list of sections, so only its page changes. */}
        <ViewTransition
          key={pathname.startsWith("/admin") ? "/admin" : pathname}
          default="none"
          enter="page-in"
          exit="page-out"
        >
          <div>
            <Caught key={pathname} message="This page stopped working. Nothing was verified or changed.">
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
      <nav className="tabs" aria-label="Main, short">
        <Tab to="/" icon="start" label="Start" />
        {TOOLS.map(([to, , label, icon]) => (
          <Tab key={to} to={to} icon={icon} label={label} />
        ))}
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
        {user && (
          <p>
            <strong>{user.full_name}</strong>, {ROLES[user.role].toLowerCase()}
          </p>
        )}
        <Links
          links={
            user
              ? [
                  ...(role === "ADMIN" ? [] : own),
                  ["/notifications", unread ? `Notifications, ${unread} new` : "Notifications"],
                  ["/history", "My verifications"],
                  ["/account", "Your account"],
                  ["/about", "About MediGuard"],
                ]
              : [
                  ["/login", "Sign in"],
                  ["/register", "Create an account"],
                  ["/about", "About MediGuard"],
                ]
          }
        />
        {role === "ADMIN" && <AdminLinks />}
        <div className="actions">
          <button type="button" onClick={() => sheet.current.close()}>
            Close menu
          </button>
          {user && (
            <button type="button" className="quiet" onClick={leave}>
              Sign out
            </button>
          )}
        </div>
      </dialog>
    </>
  );
}

const bellLabel = (unread) => (unread ? `Notifications, ${unread} new` : "Notifications");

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
  code: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 18h2v2h-2zM18 14h2M14 18v2",
  search: "M10.5 4a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13ZM15.5 15.5 20 20",
  menu: "M4 7h16M4 12h16M4 17h16",
  bell: "M6 17V11a6 6 0 0 1 12 0v6l1.5 1.5h-15zM10 21h4",
};

function Icon({ name }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d={ICONS[name]} />
    </svg>
  );
}
