import { useEffect, useId, useRef, useState } from "react";

import { suggestMedicines } from "../services/api.js";

const KINDS = { medicine: "Medicine", brand: "Brand", generic: "Generic name", ingredient: "Active ingredient" };

/** A search field that suggests names while somebody types. Arrow keys and Enter work too. */
export default function SearchBox({ label, hint, value, rare = false, onSearch }) {
  const id = useId();
  const [text, setText] = useState(value);
  const [found, setFound] = useState([]);
  const [active, setActive] = useState(-1);
  const [open, setOpen] = useState(false);
  const typed = useRef(false);
  useEffect(() => setText(value), [value]);

  useEffect(() => {
    const words = text.trim();
    if (!typed.current || words.length < 2) {
      setFound([]);
      return undefined;
    }
    const controller = new AbortController();
    const timer = setTimeout(() => {
      suggestMedicines(words, rare, controller.signal)
        .then((items) => {
          setFound(items);
          setActive(-1);
          setOpen(true);
        })
        .catch(() => {}); // the search itself reports what is wrong
    }, 180);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [text, rare]);

  function search(words) {
    typed.current = false;
    setText(words);
    setOpen(false);
    setFound([]);
    onSearch(words.trim());
  }
  const shown = open && found.length > 0;
  function keys(event) {
    if (!shown) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((now) => ((now + 1 + step + found.length + 1) % (found.length + 1)) - 1);
    } else if (event.key === "Escape") {
      event.preventDefault();
      setOpen(false);
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      search(found[active].text);
    }
  }

  return (
    <form
      role="search"
      className="search-box"
      onSubmit={(event) => {
        event.preventDefault();
        search(text);
      }}
      onBlur={(event) => event.currentTarget.contains(event.relatedTarget) || setOpen(false)}
    >
      <label htmlFor={id}>{label}</label>
      {hint && (
        <p id={`${id}-hint`} className="hint">
          {hint}
        </p>
      )}
      <div>
        <input
          id={id}
          type="search"
          role="combobox"
          autoComplete="off"
          spellCheck={false}
          enterKeyHint="search"
          minLength={2}
          maxLength={100}
          aria-autocomplete="list"
          aria-expanded={shown}
          aria-controls={`${id}-list`}
          aria-activedescendant={active >= 0 ? `${id}-${active}` : undefined}
          aria-describedby={hint ? `${id}-hint` : undefined}
          value={text}
          onChange={(event) => {
            typed.current = true;
            setText(event.target.value);
          }}
          onKeyDown={keys}
        />
        <button type="submit" className="main-action">
          Search
        </button>
        <ul id={`${id}-list`} role="listbox" aria-label="Suggestions" hidden={!shown}>
          {found.map((item, index) => (
            <li
              key={`${item.kind}-${item.text}`}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === active}
              // Before the field loses its focus.
              onPointerDown={(event) => event.preventDefault()}
              onClick={() => search(item.text)}
            >
              {item.text}
              <span className="aside">{KINDS[item.kind]}</span>
            </li>
          ))}
        </ul>
      </div>
    </form>
  );
}
