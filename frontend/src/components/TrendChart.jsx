import { Bar, BarChart, BarStack, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatDay, RESULTS } from "../text.js";
import { ToneIcon } from "./ResultMark.jsx";

// From the bottom of each bar upwards, so the suspicious part is always on top.
const ORDER = ["APPEARS_GENUINE", "UNABLE_TO_VERIFY", "SUSPICIOUS"];
const COLOURS = {
  APPEARS_GENUINE: "var(--genuine)",
  UNABLE_TO_VERIFY: "var(--unable)",
  SUSPICIOUS: "var(--suspicious)",
};

/** Checks over time, per day or per week, with the same numbers as a table. */
export default function TrendChart({ stats, heading: Heading = "h2" }) {
  const weekly = stats.days > 31;
  const bars = weekly ? byWeek(stats.daily) : stats.daily;
  return (
    <section>
      <Heading>{weekly ? "Checks per week" : "Checks per day"}</Heading>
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
      <ul className="legend" aria-hidden="true">
        {Object.entries(RESULTS).map(([status, { label, tone }]) => (
          <li key={status}>
            <ToneIcon tone={tone} />
            {label}
          </li>
        ))}
      </ul>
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
