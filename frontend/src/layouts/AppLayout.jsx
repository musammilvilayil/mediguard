import { Link, Outlet } from "react-router";

import Disclaimer from "../components/Disclaimer.jsx";

export default function AppLayout() {
  return (
    <>
      <header className="site-header">
        <Link to="/" className="brand">
          MediGuard
        </Link>
      </header>
      <main>
        <Outlet />
      </main>
      <footer className="site-footer">
        <Disclaimer />
      </footer>
    </>
  );
}
