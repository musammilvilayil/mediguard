import { NavLink } from "react-router";

/** The two kinds of reference records. Batches belong to their medicine. */
export default function RecordTabs() {
  return (
    <nav className="choice" aria-label="Records">
      <NavLink to="/admin/medicines">Medicines and batches</NavLink>
      <NavLink to="/admin/manufacturers">Manufacturers</NavLink>
    </nav>
  );
}
