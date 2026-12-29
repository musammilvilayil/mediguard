import { useRef, useState } from "react";

import MarkedPhoto from "./MarkedPhoto.jsx";

const STEPS = [1, 1.5, 2, 3, 4, 6];

/** A photo to look at closely. Larger than its frame, it can be moved by hand, wheel or arrow keys. */
export default function ZoomPhoto({ src, alt, fields }) {
  const [step, setStep] = useState(0);
  const [marks, setMarks] = useState(true);
  const frame = useRef(null);
  const held = useRef(null);

  /** Keeps the middle of the picture in the middle. */
  function zoom(next) {
    const box = frame.current;
    const x = (box.scrollLeft + box.clientWidth / 2) / box.scrollWidth;
    const y = (box.scrollTop + box.clientHeight / 2) / box.scrollHeight;
    setStep(next);
    requestAnimationFrame(() => {
      box.scrollLeft = x * box.scrollWidth - box.clientWidth / 2;
      box.scrollTop = y * box.scrollHeight - box.clientHeight / 2;
    });
  }
  const drag = {
    onPointerDown: (event) => {
      if (event.pointerType !== "mouse" || step === 0) return; // fingers scroll by themselves
      const box = frame.current;
      held.current = { x: event.clientX + box.scrollLeft, y: event.clientY + box.scrollTop };
      box.setPointerCapture(event.pointerId);
    },
    onPointerMove: (event) => {
      if (!held.current) return;
      frame.current.scrollLeft = held.current.x - event.clientX;
      frame.current.scrollTop = held.current.y - event.clientY;
    },
    onPointerUp: () => (held.current = null),
    onPointerCancel: () => (held.current = null),
  };

  return (
    <div className="zoom-photo">
      <div
        ref={frame}
        className="zoom-frame"
        data-zoomed={step > 0 || undefined}
        tabIndex={0}
        role="group"
        aria-label={`${alt}. Zoom ${STEPS[step] * 100}%`}
        {...drag}
      >
        <div style={{ inlineSize: `${STEPS[step] * 100}%` }}>
          <MarkedPhoto src={src} alt={alt} fields={marks ? fields : []} />
        </div>
      </div>
      <div className="actions">
        <button type="button" className="quiet" disabled={step === 0} onClick={() => zoom(step - 1)}>
          Zoom out
        </button>
        <button type="button" className="quiet" disabled={step === STEPS.length - 1} onClick={() => zoom(step + 1)}>
          Zoom in
        </button>
        <span className="aside" role="status">
          {STEPS[step] * 100}%
        </span>
        <label className="tick">
          <input type="checkbox" checked={marks} onChange={(event) => setMarks(event.target.checked)} />
          Show marks
        </label>
        <a href={src} target="_blank" rel="noreferrer">
          Open the photo
        </a>
      </div>
    </div>
  );
}
