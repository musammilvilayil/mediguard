import { useNavigate } from "react-router";

import PhotoButtons from "../../components/PhotoButtons.jsx";
import { keepChosen } from "../../services/recent.js";

/** Starts a verification from the start page. It runs on its own page. */
export default function QuickCheck() {
  const navigate = useNavigate();
  return (
    <section>
      <h1>Verify a medicine</h1>
      <p>Show the name, batch number and dates in one sharp photo.</p>
      <PhotoButtons
        onChoose={(photo) => {
          keepChosen(photo);
          navigate("/check");
        }}
      />
    </section>
  );
}
