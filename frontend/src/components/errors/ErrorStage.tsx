import "./errors.css";

/** The visual card: 28px radius, faint 32px grid that fades at the edges, soft orange glow behind the top. */
export function ErrorStage({ children }: { children: React.ReactNode }) {
  return (
    <div className="er-stage">
      <div className="er-grid" aria-hidden="true" />
      <div style={{ position: "relative" }}>{children}</div>
    </div>
  );
}

/** A big status code with an orange line icon in the middle, e.g. 4 [pin] 4. */
export function ErrorCode({ left, right, glyph, label }: { left: string; right: string; glyph: React.ReactNode; label: string }) {
  return (
    <div className="er-code" role="img" aria-label={label}>
      <span aria-hidden="true">{left}</span>
      <div className="er-glyph">{glyph}</div>
      <span aria-hidden="true">{right}</span>
    </div>
  );
}
