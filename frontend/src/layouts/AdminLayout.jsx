import { NavLink, Outlet } from "react-router";

import { ADMIN_SECTIONS } from "./sections.js";

/** The sections beside the page. On a phone they are in the menu at the bottom. */
export default function AdminLayout() {
  return (
    <div className="admin">
      <nav className="admin-nav" aria-label="Administration">
        <AdminLinks />
      </nav>
      <Outlet />
    </div>
  );
}

export function AdminLinks() {
  return ADMIN_SECTIONS.map(([title, links]) => (
    <div key={title}>
      <h2>{title}</h2>
      <ul>
        {links.map(([to, label]) => (
          <li key={to}>
            <NavLink to={to}>{label}</NavLink>
          </li>
        ))}
      </ul>
    </div>
  ));
}
