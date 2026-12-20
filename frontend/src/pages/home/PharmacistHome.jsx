import { useState } from "react";
import { useNavigate } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import FormField from "../../components/FormField.jsx";
import Page from "../../components/Page.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getHistory, getStats } from "../../services/api.js";
import { count } from "../../text.js";
import LastThirtyDays from "./LastThirtyDays.jsx";
import QuickCheck from "./QuickCheck.jsx";
import Queue from "./Queue.jsx";

/** The suspicious packages that nobody has written notes about come first. */
export default function PharmacistHome() {
  const open = useRequest((signal) => getHistory({ scope: "suspicious", has_notes: false, limit: 6 }, signal), []);
  const heading = open.data
    ? open.data.total === 0
      ? "Every suspicious package has notes"
      : `${count(open.data.total, "suspicious package needs", "suspicious packages need")} your notes`
    : "Suspicious packages";
  return (
    <Page title="Start" heading={heading}>
      <div className="desk">
        <Loaded request={open}>{(data) => <Queue data={data} more="/suspicious?has_notes=false" />}</Loaded>
        <div className="desk-side">
          <LookUp />
          <QuickCheck />
          <LastThirtyDays load={getStats} />
        </div>
      </div>
    </Page>
  );
}

function LookUp() {
  const [text, setText] = useState("");
  const navigate = useNavigate();
  return (
    <form
      role="search"
      className="look-up"
      onSubmit={(event) => {
        event.preventDefault();
        navigate(`/suspicious?${new URLSearchParams({ q: text.trim() })}`);
      }}
    >
      <FormField
        label="Seen this medicine or batch before?"
        type="search"
        placeholder="SMP2401A"
        required
        maxLength={100}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <button type="submit">Search</button>
    </form>
  );
}
