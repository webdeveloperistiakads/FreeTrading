/**
 * Page entrance: a CSS-only fade and rise (opacity 0 to 1, 8px up, 150ms; content is never held back for it). No JavaScript, no view transitions, so it can
 * never time out. Used by each route group's template.tsx, which remounts on every navigation.
 */
export function PageTemplate({ children }: { children: React.ReactNode }) {
  return <div className="page-enter">{children}</div>;
}
