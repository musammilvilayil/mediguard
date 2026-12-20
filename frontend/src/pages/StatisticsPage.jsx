import { useState } from "react";
import { Bar, BarChart, BarStack, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useAuth } from "../auth/AuthContext.jsx";
import { Loaded } from "../components/Feedback.jsx";
import Page from "../components/Page.jsx";
import { ToneIcon } from "../components/ResultMark.jsx";
import { useRequest } from "../hooks/useRequest.js";
import { getAdminStats, getStats } from "../services/api.js";
import { count, formatDay, formatMoment, RESULTS, REVIEWS, ROLES } from "../text.js";

const RANGES = [7, 30, 90];
// From the bottom of each bar upwards, so the suspicious part is always on top.
const ORDER = ["APPEARS_GENUINE", "UNABLE_TO_VERIFY", "SUSPICIOUS"];
const COLOURS = {
  APPEARS_GENUINE: "var(--genuine)",
  UNABLE_TO_VERIFY: "var(--unable)",
  SUSPICIOUS: "var(--suspicious)",
};

export default function StatisticsPage() {
  const { user } = useAuth();
  const admin = user.role === "ADMIN";
  const [days, setDays] = useState(30);
  const request = useRequest((signal) => (admin ? getAdminStats : getStats)(days, signal), [admin, days]);

  return (
    <Page title="Statistics" wide>
      <fieldset className="choice">
        <legend className="visually-hidden">Time range</legend>
        {RANGES.map((range) => (
          <label key={range}>
            <input type="radio" name="range" checked={days === range} onChange={() => setDays(range)} />
            Last {range} days
          </label>
        ))}
      </fieldset>
      <Loaded request={request}>
        {(data) => (
          <>
            <Results data={admin ? data.verifications : data} />
            {admin && <Service data={data} />}
          </>
        )}
      </Loaded>
    </Page>
  );
}

function Results({ data }) {
  const weekly = data.days > 31;
  const bars = weekly ? byWeek(data.daily) : data.daily;
  return (
    <>
      <section>
        <h2>{count(data.total, "check")}</h2>
        <dl className="totals">
          {Object.entries(RESULTS).map(([status, { label, tone }]) => (
            <div key={status}>
              <dt>
                <ToneIcon tone={tone} />
                {label}
              </dt>
              <dd>
                {data.by_status[status].toLocaleString("en-GB")}
                {data.total > 0 && <span>{Math.round((100 * data.by_status[status]) / data.total)}%</span>}
              </dd>
            </div>
          ))}
        </dl>
      </section>
      {data.total > 0 && (
        <section>
          <h2>{weekly ? "Checks per week" : "Checks per day"}</h2>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={bars} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--line)" />
                <XAxis
                  dataKey="day"
                  tickFormatter={shortDay}
                  tickLine={false}
                  axisLine={{ stroke: "var(--line-strong)" }}
                  tick={{ fill: "var(--ink-soft)", fontSize: 14 }}
                  minTickGap={28}
                />
                <YAxis
                  allowDecimals={false}
                  tickLine={false}
                  axisLine={false}
                  width={32}
                  tick={{ fill: "var(--ink-soft)", fontSize: 14 }}
                />
                <Tooltip content={<ChartTooltip weekly={weekly} />} cursor={{ fill: "var(--hover)" }} />
                <BarStack radius={[4, 4, 0, 0]}>
                  {ORDER.map((status) => (
                    <Bar
                      key={status}
                      dataKey={status}
                      fill={COLOURS[status]}
                      stroke="var(--surface)"
                      strokeWidth={1}
                      maxBarSize={28}
                      isAnimationActive={false}
                    />
                  ))}
                </BarStack>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <details>
            <summary>Show these numbers as a table</summary>
            <table className="numbers">
              <thead>
                <tr>
                  <th scope="col">{weekly ? "Week from" : "Day"}</th>
                  {Object.entries(RESULTS).map(([status, { label }]) => (
                    <th key={status} scope="col" className="number">
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {bars
                  .filter((bar) => ORDER.some((status) => bar[status] > 0))
                  .map((bar) => (
                    <tr key={bar.day}>
                      <th scope="row">{formatDay(bar.day)}</th>
                      {Object.keys(RESULTS).map((status) => (
                        <td key={status} className="number">
                          {bar[status]}
                        </td>
                      ))}
                    </tr>
                  ))}
              </tbody>
            </table>
            <p className="aside">{weekly ? "Weeks" : "Days"} without a check are left out. Days are in UTC.</p>
          </details>
        </section>
      )}
      {data.top_suspicious.length > 0 && (
        <section>
          <h2>Names most often on suspicious packages</h2>
          <p>A name here means its print disagreed with a record. It may be the copied brand, not the cause.</p>
          <ol className="ranking">
            {data.top_suspicious.map(({ medicine_name: name, count: number }) => (
              <li key={name}>
                <span>{name}</span>
                <span className="number">{count(number, "check")}</span>
                <span
                  className="ranking-bar"
                  style={{ inlineSize: `${(100 * number) / data.top_suspicious[0].count}%` }}
                />
              </li>
            ))}
          </ol>
        </section>
      )}
    </>
  );
}

function Service({ data }) {
  return (
    <>
      <div className="side-by-side">
        <Counts title="Accounts" names={ROLES} values={data.users_by_role} />
        <Counts title="Reports" names={REVIEWS} values={data.reports_by_status} />
        <Counts
          title="Records"
          names={{ medicines: "Medicines", batches: "Batches" }}
          values={{ medicines: data.medicines, batches: data.batches }}
        />
      </div>
      <section>
        <h2>Latest activity</h2>
        <ul className="plain-list activity">
          {data.activity.map((event, index) => (
            <li key={index}>
              <span>
                {event.by} {ACTIONS[event.kind]}
                {event.subject !== null && ` ${event.subject}`}
              </span>
              <time dateTime={event.at}>{formatMoment(event.at)}</time>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

const ACTIONS = {
  check: "made check",
  report: "reported check",
  review: "answered a report on check",
  registration: "created an account",
};

function Counts({ title, names, values }) {
  return (
    <section>
      <h2>{title}</h2>
      <dl className="counts">
        {Object.entries(names).map(([key, label]) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd>{values[key].toLocaleString("en-GB")}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function ChartTooltip({ active, payload, weekly }) {
  if (!active || !payload?.length) return null;
  const bar = payload[0].payload;
  return (
    <div className="chart-tooltip">
      <p>{weekly ? `Week from ${formatDay(bar.day)}` : formatDay(bar.day)}</p>
      <ul>
        {Object.entries(RESULTS).map(([status, { label, tone }]) => (
          <li key={status}>
            <ToneIcon tone={tone} />
            {label} <strong>{bar[status]}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Groups of seven days, counted back from today, so the last group is always complete. */
function byWeek(daily) {
  const weeks = [];
  for (let end = daily.length; end > 0; end -= 7) {
    const part = daily.slice(Math.max(0, end - 7), end);
    const sums = ORDER.map((status) => [status, part.reduce((sum, day) => sum + day[status], 0)]);
    weeks.unshift({ day: part[0].day, ...Object.fromEntries(sums) });
  }
  return weeks;
}

const shortDay = (value) => formatDay(value).replace(/ \d{4}$/, "");
