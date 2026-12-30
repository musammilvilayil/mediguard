/** Flat drawings of medicine packages. Each one stands on the lower edge of its picture. */
export default function ShelfItem({ kind }) {
  const { size, drawing } = DRAWINGS[kind];
  return (
    <svg viewBox={`0 0 ${size[0]} ${size[1]}`} style={{ inlineSize: `${size[0] / 10}em` }} aria-hidden="true">
      {drawing}
    </svg>
  );
}

const print = { fontFamily: "Gabarito Variable, sans-serif", fontWeight: 800, letterSpacing: "-0.02em" };

const Lines = ({ x, y, widths, color = "#12203f", gap = 9 }) =>
  widths.map((width, index) => (
    <rect key={index} x={x} y={y + index * gap} width={width} height="3.5" rx="1.75" fill={color} opacity="0.55" />
  ));

const DRAWINGS = {
  box: {
    size: [150, 210],
    drawing: (
      <>
        <path d="M118 12 150 0v198l-32 12z" fill="#16338a" />
        <path d="M0 12 32 0h118l-32 12z" fill="#4c71d8" />
        <path d="M0 12h118v198H0z" fill="#fff" />
        <path d="M0 122h118v88H0z" fill="#1f47b8" />
        <circle cx="92" cy="122" r="32" fill="#f2542d" />
        <text x="10" y="48" fontSize="20" fill="#12203f" style={print}>
          Samplomol
        </text>
        <text x="10" y="71" fontSize="20" fill="#1f47b8" style={print}>
          500
        </text>
        <Lines x="10" y="84" widths={[56, 40]} />
        <Lines x="10" y="180" widths={[48, 62]} color="#fff" />
      </>
    ),
  },
  carton: {
    size: [212, 142],
    drawing: (
      <>
        <path d="M186 14 212 0v128l-26 14z" fill="#741620" />
        <path d="M0 14 26 0h186l-26 14z" fill="#c74a56" />
        <path d="M0 14h186v128H0z" fill="#a3222f" />
        <svg y="14" width="186" height="128">
          <circle cx="152" cy="98" r="52" fill="none" stroke="#ffc75a" strokeWidth="11" />
        </svg>
        <text x="14" y="54" fontSize="28" fill="#fff" style={print}>
          Testifen
        </text>
        <text x="14" y="82" fontSize="28" fill="#ffc75a" style={print}>
          400
        </text>
        <path d="M14 104h82v24H14z" fill="#fff" />
        <text x="19" y="121" fontSize="13" fill="#12203f" fontFamily="Atkinson Hyperlegible Mono Variable, monospace">
          EXP 10/28
        </text>
      </>
    ),
  },
  syrup: {
    size: [104, 226],
    drawing: (
      <>
        <rect x="30" width="44" height="40" rx="6" fill="#f7f8fa" />
        <path d="M38 6v28M47 6v28M57 6v28M66 6v28" stroke="#c3ccda" strokeWidth="3" />
        <path d="M34 40h36v20c0 14 34 16 34 46v104a16 16 0 0 1-16 16H16a16 16 0 0 1-16-16V106c0-30 34-32 34-46z" fill="#6d2a12" />
        <path d="M12 112c0-18 12-24 20-30" fill="none" stroke="#b86a42" strokeWidth="6" strokeLinecap="round" />
        <rect y="118" width="104" height="78" fill="#fdf4e3" />
        <rect y="118" width="104" height="13" fill="#f4be3c" />
        <text x="10" y="160" fontSize="25" fill="#12203f" style={print}>
          Syrup
        </text>
        <Lines x="10" y="170" widths={[62, 44]} />
      </>
    ),
  },
  strip: {
    size: [104, 188],
    drawing: (
      <>
        <rect width="104" height="188" rx="9" fill="#dfe5ec" />
        <rect y="140" width="104" height="48" rx="9" fill="#146254" />
        <rect y="140" width="104" height="14" fill="#146254" />
        {[0, 1, 2, 3].flatMap((row) =>
          [0, 1].map((column) => (
            <g key={`${row}${column}`} transform={`translate(${12 + column * 43} ${12 + row * 32})`}>
              <rect width="37" height="22" rx="11" fill="#b4c0ce" />
              <path d="M12 3h7v16h-7a8 8 0 0 1 0-16z" fill="#146254" />
              <path d="M19 3h7a8 8 0 0 1 0 16h-7z" fill="#f4be3c" />
            </g>
          )),
        )}
        <text x="10" y="171" fontSize="15.5" fill="#fff" style={print}>
          Demoxil 500
        </text>
      </>
    ),
  },
  jar: {
    size: [118, 164],
    drawing: (
      <>
        <rect x="8" width="102" height="36" rx="7" fill="#1f47b8" />
        <path d="M22 5v26M36 5v26M50 5v26M66 5v26M81 5v26M96 5v26" stroke="#4c71d8" strokeWidth="4" />
        <path d="M14 36h90c10 6 14 14 14 24v88a16 16 0 0 1-16 16H16a16 16 0 0 1-16-16V60c0-10 4-18 14-24z" fill="#fff" />
        <rect y="70" width="118" height="68" fill="#a9d3f0" />
        <text x="12" y="101" fontSize="24" fill="#12203f" style={print}>
          Tablets
        </text>
        <Lines x="12" y="112" widths={[72, 50]} />
      </>
    ),
  },
  tube: {
    size: [84, 196],
    drawing: (
      <>
        <path d="M0 0h84v12H0z" fill="#d6dde6" />
        <path d="M2 12h80l-12 148H14z" fill="#fff" />
        <path d="M5.6 56h72.8l-5.4 66H11z" fill="#f2542d" />
        <text x="14" y="90" fontSize="20" fill="#fff" style={print}>
          Cream
        </text>
        <Lines x="16" y="100" widths={[44, 30]} color="#fff" />
        <path d="M18 160h48l5 36H13z" fill="#12203f" />
      </>
    ),
  },
  drops: {
    size: [78, 138],
    drawing: (
      <>
        <path d="M31 0h16l5 34H26z" fill="#146254" />
        <rect x="20" y="32" width="38" height="16" rx="4" fill="#0d463c" />
        <path d="M20 48h38c14 6 20 14 20 26v50a14 14 0 0 1-14 14H14a14 14 0 0 1-14-14V74c0-12 6-20 20-26z" fill="#f4f7fa" />
        <rect y="80" width="78" height="40" fill="#f4be3c" />
        <text x="9" y="105" fontSize="18" fill="#12203f" style={print}>
          Drops
        </text>
      </>
    ),
  },
};
