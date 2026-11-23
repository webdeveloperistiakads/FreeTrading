/** The orange line-art centre characters of the error codes. All are 150x170, drawn with the --er-line (text) and brand colours. */

export function PinGlyph() {
  return (
    <svg viewBox="0 0 150 170" aria-hidden="true">
      <circle className="er-pulse" cx="75" cy="150" r="16" fill="none" stroke="#F86B1B" strokeWidth="1.5" />
      <path d="M75 160c-3-6-52-58-52-95a52 52 0 0 1 104 0c0 37-49 89-52 95z" fill="none" stroke="#F86B1B" strokeWidth="2.2" />
      <circle cx="75" cy="66" r="24" fill="none" stroke="var(--er-line)" strokeWidth="1.6" />
      <text x="75" y="76" textAnchor="middle" fontSize="28" fontWeight="800" fill="#F86B1B" fontFamily="inherit">?</text>
    </svg>
  );
}

export function WarningRingGlyph() {
  return (
    <svg viewBox="0 0 150 170" aria-hidden="true">
      <g className="er-slow">
        <circle cx="75" cy="85" r="62" fill="none" stroke="#F86B1B" strokeWidth="2.2" strokeDasharray="14 10" />
      </g>
      <circle cx="75" cy="85" r="44" fill="none" stroke="var(--er-line)" strokeWidth="1.6" />
      <path d="M75 62v26M75 104v2" stroke="#F86B1B" strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}

export function WifiOffGlyph() {
  return (
    <svg viewBox="0 0 150 170" aria-hidden="true">
      <circle className="er-pulse" cx="75" cy="85" r="40" fill="none" stroke="#F86B1B" strokeWidth="1.5" />
      <g fill="none" stroke="var(--er-line)" strokeWidth="2" strokeLinecap="round">
        <path d="M35 72a58 58 0 0 1 80 0" />
        <path d="M50 88a36 36 0 0 1 50 0" />
        <path d="M64 103a14 14 0 0 1 22 0" />
      </g>
      <circle cx="75" cy="118" r="4" fill="#F86B1B" />
      <path d="M38 40 112 130" stroke="#F86B1B" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export function ParcelGlyph() {
  return (
    <svg viewBox="0 0 150 170" aria-hidden="true">
      <g fill="none" stroke="var(--er-line)" strokeWidth="1.8" strokeLinejoin="round">
        <path d="M30 60 75 38l45 22v56l-45 22-45-22z" />
        <path d="M30 60l45 22 45-22M75 82v56" />
      </g>
      <path d="M52 49l45 22v16" fill="none" stroke="#F86B1B" strokeWidth="2.2" strokeLinejoin="round" />
      <circle className="er-pulse" cx="75" cy="88" r="56" fill="none" stroke="#F86B1B" strokeWidth="1.2" />
    </svg>
  );
}
