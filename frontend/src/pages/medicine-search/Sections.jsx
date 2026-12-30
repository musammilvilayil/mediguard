import { NavLink } from "react-router";

/** The two sections of the search. They stay apart, because their records say different things. */
export default function Sections() {
  return (
    <nav className="choice" aria-label="Search sections">
      <NavLink to="/medicines" end>
        General Medicine Search
      </NavLink>
      <NavLink to="/medicines/rare">Rare Disease-Related Medicines</NavLink>
    </nav>
  );
}
