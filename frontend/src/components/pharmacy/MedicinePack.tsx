import { useId } from "react";
import type { Medicine } from "@/mock/medicines";

/**
 * Product renders for medicines (a pack with a blister strip, a bottle, a device), used when there is no photo file yet.
 * Ported from the approved pharmacy design. A real photo in public/images/medicine always wins (see MedicineImage).
 */

const PALETTE: [string, string][] = [
  ["#E2452F", "#F06A3B"], ["#7A3FD1", "#9B63E8"], ["#0E9F8A", "#2DBFA6"], ["#1F6FD8", "#3E8EF0"],
  ["#E9A21B", "#F5C04A"], ["#C2256A", "#E04B8A"], ["#1C9BD8", "#45B8EE"], ["#3D9A40", "#5BB85E"],
];
const BOTTLE_FORMS = ["syrup", "suspension", "liquid", "drops", "injection"];

export function packSpec(m: Medicine, index = 0) {
  const [c, c2] = PALETTE[(Number(m.id.slice(1)) + index) % PALETTE.length] as [string, string];
  const form = m.form.toLowerCase();
  const kind = form === "device" ? "device" : BOTTLE_FORMS.includes(form) ? "bottle" : "pack";
  const num = m.strength.split(" ")[0];
  return {
    kind: kind as "pack" | "bottle" | "device",
    name: `${m.brand}${/^\d/.test(num ?? "") && !m.brand.includes(num ?? "") ? ` ${num}` : ""}`.slice(0, 16),
    generic: `${m.generic} ${m.strength}`.slice(0, 30),
    sub: `${m.form} · ${m.packLabel.split(" / ")[0]}`.toUpperCase().slice(0, 20),
    c,
    c2,
    strip: !(m.unit === "box" || m.unit === "sachet"),
  };
}

const sid = (raw: string) => raw.replace(/[^a-zA-Z0-9]/g, "");
const FONT = "Plus Jakarta Sans, Arial, sans-serif";

export function PackRender({ name, generic, sub, c, c2, strip = true }: { name: string; generic: string; sub: string; c: string; c2?: string; strip?: boolean }) {
  const id = sid(useId());
  return (
    <svg className="mc-pack" viewBox="0 0 240 180" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" style={{ width: "100%", height: "100%" }}>
      <defs>
        <linearGradient id={`${id}f`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#E9ECF1" /></linearGradient>
        <linearGradient id={`${id}s`} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#D3D8E0" /><stop offset="1" stopColor="#BCC3CE" /></linearGradient>
        <linearGradient id={`${id}b`} x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor={c} /><stop offset="1" stopColor={c2 ?? c} /></linearGradient>
        <linearGradient id={`${id}m`} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#F4F6F9" /><stop offset=".45" stopColor="#C9CFD8" /><stop offset=".6" stopColor="#EEF1F5" /><stop offset="1" stopColor="#AEB6C2" /></linearGradient>
        <radialGradient id={`${id}d`} cx=".4" cy=".35" r=".7"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#CBD1DA" /></radialGradient>
      </defs>
      <ellipse cx="118" cy="160" rx="96" ry="9" fill="#000" opacity=".18" />
      <path d="M44 46 L60 30 H200 L184 46Z" fill="#F7F8FA" />
      <path d="M184 46 L200 30 V128 L184 144Z" fill={`url(#${id}s)`} />
      <rect x="44" y="46" width="140" height="98" rx="2" fill={`url(#${id}f)`} />
      <path d="M44 106 H184 V144 H44Z" fill={`url(#${id}b)`} />
      <path d="M44 106 C90 94 140 118 184 100 V108 C140 124 90 102 44 114Z" fill="#fff" opacity=".35" />
      <text x="56" y="72" fontFamily={FONT} fontWeight="800" fontSize="17" fill="#1B1F26" letterSpacing="-.4">{name}</text>
      <text x="56" y="88" fontFamily={FONT} fontWeight="600" fontSize="9.5" fill="#5E6672">{generic}</text>
      <text x="56" y="128" fontFamily={FONT} fontWeight="800" fontSize="10" fill="#fff">{sub}</text>
      {strip && (
        <g transform="translate(150 128) rotate(-8) scale(.82)">
          <rect x="0" y="0" width="104" height="50" rx="5" fill={`url(#${id}m)`} stroke="#9EA7B4" strokeWidth=".6" />
          {[0, 1, 2, 3, 4].map((i) => (
            <g key={i}>
              <ellipse cx={13 + i * 19.5} cy="15" rx="7.2" ry="6" fill={`url(#${id}d)`} stroke="#AEB6C2" strokeWidth=".5" />
              <ellipse cx={13 + i * 19.5} cy="35" rx="7.2" ry="6" fill={`url(#${id}d)`} stroke="#AEB6C2" strokeWidth=".5" />
            </g>
          ))}
          <path d="M0 25 H104" stroke="#A3ACB8" strokeWidth=".5" strokeDasharray="2 2" />
        </g>
      )}
    </svg>
  );
}

export function BottleRender({ name, generic, sub, c, top = "SYRUP", glass = "#7A3E12", glass2 = "#B8642A" }: { name: string; generic: string; sub: string; c: string; top?: string; glass?: string; glass2?: string }) {
  const id = sid(useId());
  return (
    <svg className="mc-pack" viewBox="0 0 240 180" aria-hidden="true" style={{ width: "100%", height: "100%" }}>
      <defs>
        <linearGradient id={`${id}g`} x1="0" x2="1"><stop offset="0" stopColor={glass} /><stop offset=".35" stopColor={glass2} /><stop offset="1" stopColor={glass} /></linearGradient>
        <linearGradient id={`${id}c`} x1="0" x2="1"><stop offset="0" stopColor="#E5E8ED" /><stop offset=".4" stopColor="#FFFFFF" /><stop offset="1" stopColor="#C8CED7" /></linearGradient>
      </defs>
      <ellipse cx="120" cy="165" rx="60" ry="7" fill="#000" opacity=".2" />
      <rect x="100" y="14" width="40" height="24" rx="4" fill={`url(#${id}c)`} />
      <path d="M100 22h40M100 28h40" stroke="#B5BCC6" strokeWidth=".8" />
      <path d="M104 38 h32 v8 c14 4 22 12 22 26 v84 a8 8 0 0 1-8 8 H90 a8 8 0 0 1-8-8 V72 c0-14 8-22 22-26z" fill={`url(#${id}g)`} />
      <rect x="86" y="82" width="68" height="62" rx="3" fill="#FBFBFC" />
      <rect x="86" y="82" width="68" height="16" fill={c} />
      <text x="120" y="94" textAnchor="middle" fontFamily={FONT} fontWeight="800" fontSize="9" fill="#fff">{top}</text>
      <text x="120" y="116" textAnchor="middle" fontFamily={FONT} fontWeight="800" fontSize="12" fill="#1B1F26">{name}</text>
      <text x="120" y="128" textAnchor="middle" fontFamily={FONT} fontWeight="600" fontSize="7" fill="#5E6672">{generic.slice(0, 24)}</text>
      <text x="120" y="139" textAnchor="middle" fontFamily={FONT} fontWeight="700" fontSize="7" fill={c}>{sub.split(" · ").pop()}</text>
      <path d="M92 50 c-4 6-5 14-5 22 v70" stroke="#fff" strokeOpacity=".28" strokeWidth="5" fill="none" strokeLinecap="round" />
    </svg>
  );
}

export function DeviceRender() {
  const id = sid(useId());
  return (
    <svg className="mc-pack" viewBox="0 0 240 180" aria-hidden="true" style={{ width: "100%", height: "100%" }}>
      <defs>
        <linearGradient id={`${id}a`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#DDE2E9" /></linearGradient>
        <linearGradient id={`${id}s`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2A3B4F" /><stop offset="1" stopColor="#16212E" /></linearGradient>
      </defs>
      <ellipse cx="120" cy="160" rx="84" ry="8" fill="#000" opacity=".2" />
      <rect x="58" y="30" width="124" height="126" rx="22" fill={`url(#${id}a)`} stroke="#C3CAD4" />
      <rect x="74" y="46" width="92" height="56" rx="8" fill={`url(#${id}s)`} />
      <text x="160" y="80" textAnchor="end" fontFamily={FONT} fontWeight="700" fontSize="26" fill="#8EF0C4">118</text>
      <text x="160" y="96" textAnchor="end" fontFamily={FONT} fontWeight="600" fontSize="11" fill="#8EF0C4" opacity=".75">78 · 72</text>
      <text x="82" y="60" fontFamily={FONT} fontWeight="700" fontSize="7" fill="#8EF0C4" opacity=".7">SYS</text>
      <circle cx="120" cy="128" r="13" fill="#F86B1B" />
      <circle cx="120" cy="128" r="5" fill="none" stroke="#fff" strokeWidth="2" />
      <circle cx="86" cy="128" r="6" fill="#E3E7ED" stroke="#C3CAD4" />
      <circle cx="154" cy="128" r="6" fill="#E3E7ED" stroke="#C3CAD4" />
    </svg>
  );
}

/** The render for one medicine. */
export function MedicineRender({ medicine, index = 0 }: { medicine: Medicine; index?: number }) {
  const s = packSpec(medicine, index);
  if (s.kind === "device") return <DeviceRender />;
  if (s.kind === "bottle") return <BottleRender name={s.name} generic={s.generic} sub={s.sub} c={s.c} top={medicine.form.toUpperCase().slice(0, 7)} />;
  return <PackRender name={s.name} generic={s.generic} sub={s.sub} c={s.c} c2={s.c2} strip={s.strip} />;
}
