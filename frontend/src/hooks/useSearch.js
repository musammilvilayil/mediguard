import { useEffect, useState } from "react";

/** A search box that asks the server only after typing has paused for a moment. */
export function useSearch(start = "") {
  const [text, setText] = useState(start);
  const [query, setQuery] = useState(start);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);
  return { query, field: { value: text, onChange: (event) => setText(event.target.value) } };
}
