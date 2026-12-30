import { RESULTS } from "../utils/text.js";

const SHAPES = {
  genuine: <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20Zm-1.3 14.2-4-4 1.6-1.6 2.4 2.4 5-5 1.6 1.6-6.6 6.6Z" />,
  suspicious: <path d="M12 2 .8 21.5h22.4L12 2Zm-1.2 7h2.4v6.2h-2.4V9Zm0 7.7h2.4V19h-2.4v-2.3Z" />,
  unable: <path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20ZM6.5 10.8h11v2.4h-11v-2.4Z" />,
};

export function ToneIcon({ tone }) {
  return (
    <svg className="tone-icon" data-tone={tone} viewBox="0 0 24 24" aria-hidden="true">
      {SHAPES[tone]}
    </svg>
  );
}

/** A state in words, with a shape, so it never depends on colour alone. */
export function Mark({ label, tone }) {
  return (
    <span className="result-mark">
      <ToneIcon tone={tone} />
      {label}
    </span>
  );
}

export default function ResultMark({ status }) {
  return <Mark {...RESULTS[status]} />;
}
