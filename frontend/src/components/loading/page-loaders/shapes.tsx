import type { LoaderVariant } from "@/lib/page-loaders";
import { useId } from "react";

/**
 * The 14 loader drawings (viewBox 0 0 96 96). Classes: s = drawn text-colour line, m = muted, o = orange line, fo = orange fill,
 * d1..d4 = draw delays, late = fades in at .75s. All motion is in page-loader.css.
 */
const S = (p: { d: string; c?: string }) => <path className={`s ${p.c ?? ""}`} pathLength={1} d={p.d} />;

function Help() {
  return (
    <>
      <circle className="s" pathLength={1} cx="48" cy="48" r="30" />
      <circle className="s d1" pathLength={1} cx="48" cy="48" r="13" />
      {["M48 9v6", "M87 48h-6", "M48 87v-6", "M9 48h6"].map((d, i) => <path key={d} className={`s m d${(i % 4) + 1}`} pathLength={1} d={d} />)}
      <circle className="ring" cx="48" cy="48" r="21.5" />
    </>
  );
}
function Howto() {
  return (
    <>
      <S d="M16 48H80" c="m" />
      {[16, 37, 59, 80].map((x, i) => <circle key={x} className={`s d${i + 1}`} pathLength={1} cx={x} cy="48" r="6.5" />)}
      {[16, 37, 59, 80].map((x, i) => <circle key={`f${x}`} className="nf fo" cx={x} cy="48" r="6.5" style={{ animationDelay: `${i * 0.25}s` }} />)}
      <path className="o late" pathLength={1} d="M42 68l4.5 4.5L55 63" />
    </>
  );
}
function Track() {
  return (
    <>
      <path className="s m route" pathLength={1} d="M14 76 C26 50 44 82 56 56 S74 34 80 34" />
      <circle className="fo late" cx="14" cy="76" r="2.6" />
      <ellipse className="o ripple" cx="80" cy="35" rx="5" ry="2" />
      <g className="pin">
        <path className="o" d="M80 34c-7-8-10-12-10-17a10 10 0 0 1 20 0c0 5-3 9-10 17z" />
        <circle className="fo" cx="80" cy="17" r="3.4" />
      </g>
    </>
  );
}
function Returns() {
  return (
    <>
      <S d="M36 42 48 36l12 6v14l-12 6-12-6z" />
      <S d="M36 42l12 6 12-6M48 48v14" c="d1" />
      <g className="ccw">
        <path className="s m d2" pathLength={1} d="M48 18 A30 30 0 1 1 22 33" />
        <path className="o late" d="M15.7 36 L22 33 L22.6 40" />
      </g>
    </>
  );
}
function Contact() {
  return (
    <>
      <S d="M20 24h56a8 8 0 0 1 8 8v26a8 8 0 0 1-8 8H48L34 80V66H20a8 8 0 0 1-8-8V32a8 8 0 0 1 8-8z" />
      {[36, 48, 60].map((x, i) => <circle key={x} className="dot fo" cx={x} cy="46" r="3.6" style={{ animationDelay: `${i * 0.15}s` }} />)}
    </>
  );
}
function About() {
  return (
    <>
      <circle className="s d1" style={{ stroke: "var(--brand)", strokeWidth: 1.8 }} pathLength={1} cx="48" cy="48" r="38" />
      <circle className="mdash late" cx="48" cy="48" r="44" />
      <g className="logo-in" transform="translate(22 22) scale(.52)">
        <circle cx="50" cy="50" r="47" fill="#3A3D42" />
        <ellipse cx="50" cy="50" rx="47" ry="39" transform="rotate(-25 50 50)" fill="#F86B1B" />
        <path d="M35 72 V45 Q35 33 47 33 H66 L63 41 H48 Q44 41 44 45 V68 Z" fill="#fff" />
        <path d="M47 47 H66 L63 54 H58 V76 L50 72 V54 H47 Z" fill="#fff" />
      </g>
      <g className="orbit"><circle className="fo" cx="48" cy="4" r="2.6" /></g>
    </>
  );
}
function Terms() {
  return (
    <>
      <S d="M26 10h30l16 16v60H26z" />
      <S d="M56 10v16h16" c="d1" />
      {[40, 50, 60, 70].map((y, i) => <path key={y} className={`wr ${i === 1 ? "o" : "t"}`} pathLength={1} d={`M34 ${y}h${i === 3 ? 18 : 28}`} style={{ animationDelay: `${0.9 + i * 0.22}s` }} />)}
    </>
  );
}
function Privacy() {
  const id = useId();
  const d = "M48 10l30 10v24c0 20-13 34-30 42C31 78 18 64 18 44V20z";
  return (
    <>
      <defs><clipPath id={id}><path d={d} /></clipPath></defs>
      <S d={d} />
      <g className="late"><circle className="fo" cx="48" cy="42" r="5" /><path className="fo" d="M48 46l-4.2 15h8.4z" /></g>
      <g clipPath={`url(#${id})`}><path className="o scan" d="M14 14H82" /></g>
    </>
  );
}
function Refund() {
  return (
    <>
      <g className="fall"><g className="flip"><circle className="o" cx="48" cy="0" r="11" /><text x="48" y="5" textAnchor="middle" fontSize="14" fontWeight="700" fill="#F86B1B" stroke="none">৳</text></g></g>
      <path className="wal" fill="var(--bg)" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" pathLength={1} d="M14 36h60a8 8 0 0 1 8 8v30a8 8 0 0 1-8 8H22a8 8 0 0 1-8-8z" />
      <S d="M14 36l46-12 6 12" c="d1" />
      <S d="M82 52H68a5 5 0 0 0 0 10h14" c="d2" />
    </>
  );
}
function Ship() {
  return (
    <>
      <path className="belt" d="M6 70H90" />
      {[18, 38, 58, 78].map((x) => <g key={x}><circle className="s m" pathLength={1} cx={x} cy="77" r="5" /><path className="spoke" d={`M${x} 77h4.5`} style={{ transformOrigin: `${x}px 77px` }} /></g>)}
      <g className="parcel">
        <path className="t" d="M-12 0l12-6 12 6v12l-12 6-12-6z" fill="none" />
        <path className="o" d="M0 -6v18M-6 -3l12 6" />
      </g>
    </>
  );
}
function Sell() {
  const x = (i: number) => 12 + i * 14.4;
  return (
    <>
      <S d="M18 51v31h60V51" />
      {[0, 1, 2, 3, 4].map((i) => <path key={i} className={`s awn ${i % 2 === 0 ? `a${i / 2}` : ""}`} pathLength={1} d={`M${x(i)} 24h14.4V44a7.2 7.2 0 0 1-14.4 0z`} />)}
      <S d="M18 24L22 12h52l4 12" c="d1" />
      <S d="M40 82V62h16v20" c="d2" />
      <g className="open"><path className="o" d="M62 60h12v8H62z" /><path className="o" d="M65 64h6" /></g>
    </>
  );
}
function Login() {
  return (
    <>
      {["M40 64v-8a8 8 0 0 1 16 0v10", "M33 68V56a15 15 0 0 1 30 0v14", "M26 64V56a22 22 0 0 1 44 0v6", "M20 52a28 28 0 0 1 56 0v4", "M48 58v14c0 4-2 7-4 9"].map((d, i) => <path key={d} className="s" pathLength={1} d={d} style={{ animationDelay: `${i * 0.1}s` }} />)}
      <path className="o scan" d="M16 0H80" />
    </>
  );
}
function Plans() {
  return (
    <>
      <S d="M12 82H84" />
      {[[22, 30, false], [44, 44, false], [66, 58, true]].map(([x, h, hot], i) => (
        <rect key={String(x)} className={`bar ${hot ? "fo" : "t"}`} x={Number(x)} y={82 - Number(h)} width="16" height={Number(h)} rx="4" style={{ animationDelay: `${i * 0.15}s` }} fill={hot ? undefined : "none"} />
      ))}
      <path className="o late" pathLength={1} d="M67 20l7-7 7 7" />
    </>
  );
}
function Spolicy() {
  return (
    <>
      <S d="M24 18h48v66H24z" />
      <S d="M38 12h20v10H38z" c="d1" />
      {[34, 50, 66].map((y, i) => (
        <g key={y}>
          <rect className="s d2" pathLength={1} x="32" y={y} width="11" height="11" rx="2.5" />
          <path className="o tick" pathLength={1} d={`M34.5 ${y + 5.5}l3 3 5-6`} style={{ animationDelay: `${0.9 + i * 0.3}s` }} />
          <path className="s m d3" pathLength={1} d={`M51 ${y + 5.5}h13`} />
        </g>
      ))}
    </>
  );
}

export const shapes: Record<LoaderVariant, () => React.JSX.Element> = { help: Help, howto: Howto, track: Track, returns: Returns, contact: Contact, about: About, terms: Terms, privacy: Privacy, refund: Refund, ship: Ship, sell: Sell, login: Login, plans: Plans, spolicy: Spolicy };
