"use client";

import { useEffect, useMemo, useState } from "react";
import { Copy, Crosshair, MapPin, Minus, NavigationArrow, Plus } from "@phosphor-icons/react";
import { useToast } from "@/components/ui/overlays";
import { isOpenNow, isReal, siteInfo } from "@/lib/content/site";
import "./office-map.css";

/** Fixed-seed random so the buildings never change between renders. */
function rng(seed: number) {
  let a = seed;
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const XS = [0, 103, 210, 318, 400];
const YS = [0, 55, 130, 205, 260];
const PIN = { x: 210, y: 130 };

function Streets() {
  const cells = useMemo(() => {
    const r = rng(7);
    const out: { x: number; y: number; w: number; h: number; kind: "block" | "park" | "lake"; b: { x: number; y: number; w: number; h: number }[]; trees: { x: number; y: number }[] }[] = [];
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
      const x = XS[i]! + 5, y = YS[j]! + 5, w = XS[i + 1]! - XS[i]! - 10, h = YS[j + 1]! - YS[j]! - 10;
      const kind = i === 0 && j === 0 ? "park" : i === 3 && j === 3 ? "lake" : "block";
      const b: { x: number; y: number; w: number; h: number }[] = [];
      const trees: { x: number; y: number }[] = [];
      if (kind === "block") {
        const n = 3 + Math.floor(r() * 2);
        for (let k = 0; k < n; k++) {
          const bw = 12 + r() * (w / 2 - 6), bh = 9 + r() * (h / 2 - 6);
          b.push({ x: x + 4 + r() * (w - bw - 8), y: y + 4 + r() * (h - bh - 8), w: bw, h: bh });
        }
      } else if (kind === "park") for (let k = 0; k < 9; k++) trees.push({ x: x + 8 + r() * (w - 16), y: y + 8 + r() * (h - 16) });
      out.push({ x, y, w, h, kind, b, trees });
    }
    return out;
  }, []);
  return (
    <g>
      <rect width="400" height="260" style={{ fill: "var(--m-land)" }} />
      {cells.map((c, i) => (
        <g key={i}>
          <rect x={c.x} y={c.y} width={c.w} height={c.h} rx="6" style={{ fill: c.kind === "park" ? "var(--m-park)" : c.kind === "lake" ? "var(--m-water)" : "var(--m-block)" }} />
          {c.b.map((b, k) => <rect key={k} x={b.x} y={b.y} width={b.w} height={b.h} rx="2" style={{ fill: "var(--m-bld)" }} />)}
          {c.trees.map((t, k) => <circle key={k} cx={t.x} cy={t.y} r="3" style={{ fill: "var(--m-tree)" }} />)}
        </g>
      ))}
      {/* lake with curved shore */}
      <path d="M326 215 Q345 208 362 218 T395 214 V255 H326 Z" style={{ fill: "var(--m-water2)" }} />
      <path d="M326 215 Q345 208 362 218 T395 214" fill="none" strokeWidth="1.2" style={{ stroke: "var(--m-water)" }} />
      {/* minor roads */}
      {[103, 318].map((x) => <path key={x} d={`M${x} 0V260`} strokeWidth="7" strokeLinecap="round" style={{ stroke: "var(--m-road)" }} />)}
      {[55, 205].map((y) => <path key={y} d={`M0 ${y}H400`} strokeWidth="7" strokeLinecap="round" style={{ stroke: "var(--m-road)" }} />)}
      {/* road 4 and main road */}
      <path d="M210 0V260" strokeWidth="7" strokeLinecap="round" style={{ stroke: "var(--m-road)" }} />
      <path d="M0 130H400" strokeWidth="13" strokeLinecap="round" style={{ stroke: "var(--m-main)" }} />
      {/* link road (diagonal) */}
      <path d="M-10 240 L410 30" strokeWidth="10" strokeLinecap="round" style={{ stroke: "var(--m-hw)" }} />
      <path d="M-10 240 L410 30" strokeWidth="1" strokeDasharray="6 5" style={{ stroke: "var(--m-land)" }} />
      <g fontSize="6.5" fontWeight="700" letterSpacing=".06em" textAnchor="middle" style={{ fill: "var(--m-label)" }}>
        <text x="70" y="132.3">MAIN ROAD</text>
        <text x="288" y="111" transform="rotate(-26.6 288 111)">LINK ROAD</text>
        <text x="212" y="35" transform="rotate(90 212 35)">ROAD 4</text>
        <text x="52" y="34">PARK</text>
        <text x="362" y="240">LAKE</text>
      </g>
    </g>
  );
}

/** A realistic street-map card (no API key needed): theme colours, pin with pulse, zoom, directions and copy. */
export function OfficeMap() {
  const [zoom, setZoom] = useState(1);
  const [open, setOpen] = useState<boolean | null>(null);
  const push = useToast((s) => s.push);
  useEffect(() => { setOpen(isOpenNow()); const t = setInterval(() => setOpen(isOpenNow()), 60000); return () => clearInterval(t); }, []);
  const real = isReal(siteInfo.officeAddress);
  const q = encodeURIComponent(siteInfo.address);
  const dir = `https://www.google.com/maps/dir/?api=1&destination=${q}`;
  const view = `https://www.google.com/maps/search/?api=1&query=${q}`;
  const link = (href: string, label: string, primary: boolean, icon: React.ReactNode, extra?: string) =>
    real ? (
      <a href={href} target="_blank" rel="noopener noreferrer" className={`ff-btn ${primary ? "ff-btn-primary" : "ff-btn-secondary"} ${extra ?? ""}`}>{icon}{label}</a>
    ) : (
      <span role="link" aria-disabled="true" title="Address coming soon" className={`ff-btn ${primary ? "ff-btn-primary" : "ff-btn-secondary"} om-off ${extra ?? ""}`}>{icon}{label}</span>
    );
  return (
    <div className="grid gap-3">
      <div className="om-card" role="img" aria-label="Map showing the Freya Trading head office">
        <div className="om-zoom" style={{ transform: `scale(${zoom})`, transformOrigin: `${(PIN.x / 400) * 100}% ${(PIN.y / 260) * 100}%` }} aria-hidden="true">
          <svg viewBox="0 0 400 260" preserveAspectRatio="xMidYMid slice" width="400" height="260" className="om-svg">
            <Streets />
            <ellipse cx={PIN.x} cy={PIN.y + 1} rx="6" ry="2.4" fill="rgba(0,0,0,.28)" />
            <circle className="om-pulse" cx={PIN.x} cy={PIN.y} r="7" fill="none" stroke="#F86B1B" strokeWidth="1.6" />
            <path d={`M${PIN.x} ${PIN.y} C${PIN.x - 3} ${PIN.y - 7} ${PIN.x - 9} ${PIN.y - 11} ${PIN.x - 9} ${PIN.y - 18} A9 9 0 1 1 ${PIN.x + 9} ${PIN.y - 18} C${PIN.x + 9} ${PIN.y - 11} ${PIN.x + 3} ${PIN.y - 7} ${PIN.x} ${PIN.y}Z`} fill="#F86B1B" stroke="#fff" strokeWidth="1.6" />
            <circle cx={PIN.x} cy={PIN.y - 18} r="3.4" fill="#fff" />
            <g transform={`translate(${PIN.x + 14} ${PIN.y - 42})`}>
              <path d="M0 14 L-5 18 L0 22" style={{ fill: "var(--m-bubble)", stroke: "var(--m-bubble-line)" }} strokeWidth="1" strokeLinejoin="round" />
              <rect x="0" y="0" width="100" height="32" rx="8" style={{ fill: "var(--m-bubble)", stroke: "var(--m-bubble-line)" }} strokeWidth="1" />
              <path d="M0.6 12 V24" strokeWidth="2" style={{ stroke: "var(--m-bubble)" }} />
              <text x="9" y="14" fontSize="8" fontWeight="800" style={{ fill: "var(--m-ink)" }}>Freya Trading HQ</text>
              <text x="9" y="25" fontSize="6.5" fontWeight="600" style={{ fill: "var(--m-label)" }}>Head office</text>
            </g>
          </svg>
        </div>
        <span className="om-chip"><i data-open={open === null ? undefined : String(open)} />{open === null ? " " : open ? "Open now" : "Closed now"}</span>
        <div className="om-ctrl">
          <div className="om-zoombtns">
            <button type="button" aria-label="Zoom in" onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.3).toFixed(1)))}><Plus size="1rem" weight="bold" /></button>
            <button type="button" aria-label="Zoom out" onClick={() => setZoom((z) => Math.max(1, +(z - 0.3).toFixed(1)))}><Minus size="1rem" weight="bold" /></button>
          </div>
          <button type="button" className="om-recenter" aria-label="Recenter map" onClick={() => setZoom(1)}><Crosshair size="1.05rem" weight="bold" /></button>
        </div>
      </div>
      <div className="om-actions">
        {link(dir, "Get directions", true, <NavigationArrow size="1.1rem" weight="bold" aria-hidden="true" />, "om-dir")}
        {link(view, "Open in Maps", false, <MapPin size="1.1rem" weight="bold" aria-hidden="true" />, "om-view")}
        <button type="button" className="ff-btn ff-btn-secondary om-copy" aria-label="Copy address" disabled={!real} title={real ? undefined : "Address coming soon"} onClick={() => { void navigator.clipboard?.writeText(siteInfo.address); push("Address copied"); }}><Copy size="1.1rem" weight="bold" /></button>
      </div>
    </div>
  );
}
