import { useState } from "react";
import { Link } from "react-router";

import { Loaded } from "../../components/Feedback.jsx";
import Page from "../../components/Page.jsx";
import Pager from "../../components/Pager.jsx";
import { useRequest } from "../../hooks/useRequest.js";
import { getNotifications, markRead } from "../../services/api.js";
import { formatMoment } from "../../utils/text.js";

const PAGE = 20;

export default function NotificationsPage() {
  const [offset, setOffset] = useState(0);
  const request = useRequest((signal) => getNotifications({ limit: PAGE, offset }, signal), [offset]);
  return (
    <Page
      title="Notifications"
      actions={
        request.data?.unread > 0 && (
          <button type="button" className="quiet" onClick={() => markRead().then(request.reload)}>
            Mark all as read
          </button>
        )
      }
    >
      <Loaded request={request}>
        {({ total, items }) =>
          total === 0 ? (
            <p className="empty">Nothing yet. Messages about your expert reviews appear here.</p>
          ) : (
            <>
              <NotificationList items={items} />
              <Pager total={total} limit={PAGE} offset={offset} onMove={setOffset} />
            </>
          )
        }
      </Loaded>
    </Page>
  );
}

export function NotificationList({ items }) {
  return (
    <ul className="messages">
      {items.map((item) => (
        <li key={item.notification_id} data-new={!item.is_read || undefined}>
          <h3>
            {item.link ? (
              <Link to={item.link} onClick={() => !item.is_read && markRead([item.notification_id])}>
                {item.title}
              </Link>
            ) : (
              item.title
            )}
          </h3>
          <p>{item.message}</p>
          <p className="aside">
            <time dateTime={item.created_at}>{formatMoment(item.created_at)}</time>
            {!item.is_read && ". New"}
          </p>
        </li>
      ))}
    </ul>
  );
}
