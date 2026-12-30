import { Bar, BarChart, BarStack, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { formatDay, RESULTS } from "../utils/text.js";
import { ToneIcon } from "./ResultMark.jsx";

// From the bottom of each bar upwards, so the suspicious part is always on top.
const ORDER = ["APPEARS_GENUINE", "UNABLE_TO_VERIFY", "SUSPICIOUS"];
const COLOURS = {
  APPEARS_GENUINE: "var(--genuine)",
  UNABLE_TO_VERIFY: "var(--unable)",
  SUSPICIOUS: "var(--suspicious)",
};

const VERIFICATIONS = {
  name: "Verifications",
  series: Object.entries(RESULTS).map(([key, { label, tone }]) => ({ key, label, tone, colour: COLOURS[key] })),
  order: ORDER,
};

/**
 * Numbers over time, per day or per week, with the same numbers as a table. Without `measure`
 * ({ key, name }) it shows the three results of the verifications on top of each other.
 */
export default function TrendChart({ stats, measure }) {
  const weekly = stats.days > 31;
  const { name, series, order } = measure
    ? { name: measure.name, series: [{ ...measure, label: measure.name, colour: "var(--link)" }], order: [measure.key] }
    : VERIFICATIONS;
  const bars = weekly ? byWeek(stats.daily, order) : stats.daily;
  const every = weekly ? "week" : "day";
  return (
    <section>
      <h2>
        {name} per {every}
      </h2>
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
            <Tooltip content={<ChartTooltip weekly={weekly} series={series} />} cursor={{ fill: "var(--hover)" }} />
            <BarStack radius={[4, 4, 0, 0]}>
              {order.map((key) => (
                <Bar
                  key={key}
                  dataKey={key}
                  fill={series.find((one) => one.key === key).colour}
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
      {series.length > 1 && (
        <ul className="legend" aria-hidden="true">
          {series.map(({ key, label, tone }) => (
            <li key={key}>
              <ToneIcon tone={tone} />
              {label}
            </li>
          ))}
        </ul>
      )}
      <details>
        <summary>Show these numbers as a table</summary>
        <table className="numbers">
          <thead>
            <tr>
              <th scope="col">{weekly ? "Week from" : "Day"}</th>
              {series.map(({ key, label }) => (
                <th key={key} scope="col" className="number">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {bars
              .filter((bar) => order.some((key) => bar[key] > 0))
              .map((bar) => (
                <tr key={bar.day}>
                  <th scope="row">{formatDay(bar.day)}</th>
                  {series.map(({ key }) => (
                    <td key={key} className="number">
                      {bar[key]}
                    </td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
        <p className="aside">{weekly ? "Weeks" : "Days"} with only zeros are left out. Days are in UTC.</p>
      </details>
    </section>
  );
}

function ChartTooltip({ active, payload, weekly, series }) {
  if (!active || !payload?.length) return null;
  const bar = payload[0].payload;
  return (
    <div className="chart-tooltip">
      <p>{weekly ? `Week from ${formatDay(bar.day)}` : formatDay(bar.day)}</p>
      <ul>
        {series.map(({ key, label, tone }) => (
          <li key={key}>
            {tone && <ToneIcon tone={tone} />}
            {label} <strong>{bar[key]}</strong>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Groups of seven days, counted back from today, so the last group is always complete. */
function byWeek(daily, keys) {
  const weeks = [];
  for (let end = daily.length; end > 0; end -= 7) {
    const part = daily.slice(Math.max(0, end - 7), end);
    const sums = keys.map((key) => [key, part.reduce((sum, day) => sum + day[key], 0)]);
    weeks.unshift({ day: part[0].day, ...Object.fromEntries(sums) });
  }
  return weeks;
}

const shortDay = (value) => formatDay(value).replace(/ \d{4}$/, "");
