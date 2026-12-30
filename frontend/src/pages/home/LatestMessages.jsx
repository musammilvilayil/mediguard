import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getNotifications } from "../../services/api.js";
import { NotificationList } from "../account/NotificationsPage.jsx";

export default function LatestMessages({ title, empty }) {
  const request = useRequest((signal) => getNotifications({ limit: 4 }, signal), []);
  return (
    <section>
      <div className="section-head">
        <h2>{title}</h2>
        {request.data?.total > 4 && <Link to="/notifications">See all</Link>}
      </div>
      <Loaded request={request}>
        {({ items }) => (items.length === 0 ? <p>{empty}</p> : <NotificationList items={items} />)}
      </Loaded>
    </section>
  );
}
