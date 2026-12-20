import { useNavigate } from "react-router";

import PhotoButtons from "../../components/PhotoButtons.jsx";
import { keepChosen } from "../../services/recent.js";

/** Starts a check from the start page. The check itself runs on its own page. */
export default function QuickCheck({ heading: Heading = "h2" }) {
  const navigate = useNavigate();
  return (
    <section className={Heading === "h1" ? "band quick-check" : "quick-check"}>
      <div className="viewfinder">
        <Heading>Check a package</Heading>
        <p>Show the name, batch number and dates in one sharp photo.</p>
        <PhotoButtons
          onChoose={(photo) => {
            keepChosen(photo);
            navigate("/check");
          }}
        />
      </div>
    </section>
  );
}
