/** Small DOM animations that live outside React: fly-to-cart and the order-placed confetti. Transform and opacity only. */

const reduced = () => typeof window === "undefined" || window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** A small copy of the product photo flies in an arc to the header Cart button (400ms). */
export function flyToCart(source: Element | null) {
  if (reduced() || !source) return;
  const button = document.querySelector("[data-cart-button]");
  if (!button) return;
  const s = source.getBoundingClientRect();
  const c = button.getBoundingClientRect();
  if (s.width === 0 || c.width === 0) return;

  const photo = source.querySelector("img")?.currentSrc;
  const size = Math.min(96, s.width);
  const el = document.createElement("div");
  Object.assign(el.style, {
    position: "fixed",
    left: "0",
    top: "0",
    width: `${size}px`,
    height: `${size}px`,
    borderRadius: "14px",
    overflow: "hidden",
    zIndex: "120",
    pointerEvents: "none",
    background: photo ? `center / cover url("${photo}")` : "var(--brand)",
    boxShadow: "0 10px 30px rgb(0 0 0 / 0.28)",
    willChange: "transform, opacity",
  } as Partial<CSSStyleDeclaration>);
  document.body.appendChild(el);

  const x0 = s.left + s.width / 2 - size / 2;
  const y0 = s.top + s.height / 2 - size / 2;
  const x1 = c.left + c.width / 2 - size / 2;
  const y1 = c.top + c.height / 2 - size / 2;
  const peakX = (x0 + x1) / 2;
  const peakY = Math.min(y0, y1) - 110; // the arc rises above both ends

  const anim = el.animate(
    [
      { transform: `translate(${x0}px, ${y0}px) scale(1)`, opacity: 1, offset: 0 },
      { transform: `translate(${peakX}px, ${peakY}px) scale(0.6)`, opacity: 1, offset: 0.5 },
      { transform: `translate(${x1}px, ${y1}px) scale(0.12)`, opacity: 0.5, offset: 1 },
    ],
    { duration: 400, easing: "cubic-bezier(0.4, 0, 0.2, 1)" },
  );
  anim.onfinish = () => el.remove();
}

/** A short, light confetti burst in brand colours (orange, ink, soft peach). Runs once, under one second. */
export function fireConfetti() {
  if (reduced()) return;
  const css = getComputedStyle(document.documentElement);
  const colors = [css.getPropertyValue("--brand"), css.getPropertyValue("--ink"), css.getPropertyValue("--tint-peach")].map((c) => c.trim());
  const layer = document.createElement("div");
  Object.assign(layer.style, { position: "fixed", inset: "0", zIndex: "120", pointerEvents: "none", overflow: "hidden" } as Partial<CSSStyleDeclaration>);
  document.body.appendChild(layer);

  const originX = window.innerWidth / 2;
  const originY = window.innerHeight * 0.38;
  for (let i = 0; i < 44; i++) {
    const piece = document.createElement("span");
    const w = 6 + Math.random() * 6;
    Object.assign(piece.style, {
      position: "absolute",
      left: `${originX}px`,
      top: `${originY}px`,
      width: `${w}px`,
      height: `${w * (0.5 + Math.random() * 0.8)}px`,
      background: colors[i % colors.length] || "#F86B1B",
      borderRadius: Math.random() > 0.6 ? "50%" : "2px",
      willChange: "transform, opacity",
    } as Partial<CSSStyleDeclaration>);
    layer.appendChild(piece);

    const angle = Math.random() * Math.PI * 2;
    const power = 90 + Math.random() * 170;
    const dx = Math.cos(angle) * power;
    const dy = Math.sin(angle) * power - 60;
    const spin = (Math.random() - 0.5) * 720;
    piece.animate(
      [
        { transform: "translate(0, 0) rotate(0deg)", opacity: 1 },
        { transform: `translate(${dx}px, ${dy}px) rotate(${spin / 2}deg)`, opacity: 1, offset: 0.55 },
        { transform: `translate(${dx * 1.1}px, ${dy + 140}px) rotate(${spin}deg)`, opacity: 0 },
      ],
      { duration: 800 + Math.random() * 150, easing: "cubic-bezier(0.2, 0.7, 0.3, 1)", fill: "forwards" },
    );
  }
  setTimeout(() => layer.remove(), 1100);
}
