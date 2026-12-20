import { useEffect, useState } from "react";

/** A search box that asks the server only after typing has paused for a moment. */
export function useSearch() {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 300);
    return () => clearTimeout(timer);
  }, [text]);
  return { query, field: { value: text, onChange: (event) => setText(event.target.value) } };
}
