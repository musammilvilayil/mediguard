import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getProfessionals } from "../../services/api.js";
import { APPROVALS, formatWait } from "../../utils/text.js";

export default function ProfessionalsPage() {
  const request = useRequest(getProfessionals, []);
  return (
    <Page
      title="Professional activity"
      intro="Who has how many requests, and how fast the answers come."
      actions={
        <Link to="/admin/users?role=HEALTHCARE_PROFESSIONAL" className="button quiet">
          Manage the accounts
        </Link>
      }
    >
      <Loaded request={request}>
        {(people) =>
          people.length === 0 ? (
            <p className="empty">There are no healthcare professionals yet.</p>
          ) : (
            <table className="stacking">
              <caption className="visually-hidden">Healthcare professionals</caption>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Account</th>
                  <th scope="col" className="number">
                    Open
                  </th>
                  <th scope="col" className="number">
                    Completed
                  </th>
                  <th scope="col">Usual time to answer</th>
                  <th scope="col">Last active</th>
                </tr>
              </thead>
              <tbody>
                {people.map((person) => (
                  <tr key={person.user_id}>
                    <th scope="row">
                      <Link to={`/admin/reviews?professional=${person.user_id}`}>{person.full_name}</Link>
                      <span className="aside">
                        {[person.designation, person.organisation].filter(Boolean).join(", ")}
                      </span>
                    </th>
                    <td data-label="Account">
                      {person.is_active ? APPROVALS[person.approval_status] : "Switched off"}
                    </td>
                    <td data-label="Open" className="number">
                      {person.open}
                    </td>
                    <td data-label="Completed" className="number">
                      {person.completed}
                    </td>
                    <td data-label="Usual time">{formatHours(person.median_hours)}</td>
                    <td data-label="Last active">
                      {person.last_activity ? formatWait(person.last_activity) : "Not yet"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        }
      </Loaded>
    </Page>
  );
}

/** Half of the answers came within this time. */
export function formatHours(hours) {
  if (hours === null || hours === undefined) return "No answer yet";
  if (hours < 1) return "Under an hour";
  if (hours < 48) return `${Math.round(hours)} ${Math.round(hours) === 1 ? "hour" : "hours"}`;
  return `${Math.round(hours / 24)} days`;
}
