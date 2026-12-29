import { lazy, Suspense } from "react";

import Caught from "./Caught.jsx";
import { Loading } from "./Feedback.jsx";

// The drawing library is as large as the rest of the site, so it loads by itself.
const TrendChart = lazy(() => import("./TrendChart.jsx"));

export default function Trend({ stats, measure }) {
  return (
    <Caught message="The chart did not load.">
      <Suspense fallback={<Loading>Loading the chart…</Loading>}>
        <TrendChart stats={stats} measure={measure} />
      </Suspense>
    </Caught>
  );
}
