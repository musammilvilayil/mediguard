const STEPS = [
  { label: "Send the photo", during: ["sending", "waiting"] },
  { label: "Look for blur, dark areas and reflections", during: ["quality"] },
  { label: "Find the package", during: ["detection"] },
  { label: "Read the print and any QR code", during: ["ocr", "cnn"] },
  { label: "Fill in the form for you", during: ["opinion", "matching"] },
];
const NOW = {
  waiting: "Another photo is being checked first. Yours is next.",
  ocr: "This step takes the longest.",
  opinion: "Waiting for the second opinion from Gemini.",
};

/** The steps of reading a photo, as the server reports them. */
export default function CheckSteps({ step }) {
  const current = STEPS.findIndex(({ during }) => during.includes(step));
  return (
    <>
      <p className="visually-hidden" role="status">
        Step {current + 1} of {STEPS.length}: {STEPS[current].label}. {NOW[step]}
      </p>
      <ol className="steps">
        {STEPS.map(({ label }, index) => (
          <li key={label} data-state={index < current ? "done" : index === current ? "now" : "next"}>
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="m5 12.5 4.5 4.5L19 7.5" />
            </svg>
            <div>
              <p>{label}</p>
              {index === current && NOW[step] && <p className="aside">{NOW[step]}</p>}
            </div>
          </li>
        ))}
      </ol>
    </>
  );
}
