/**
 * The inline SVG of the truck splash. A server component: it ships as plain HTML (no client JavaScript, no extra request).
 * Every part is its own group with a data-t name, so the timeline in truck-timeline.ts can animate it separately.
 *
 * The resting pose is the LOGO (orange FT circle + "Freya Trading"); the truck parts start hidden. The timeline then
 * morphs the wordmark underlay into the cargo box and the circle into two wheels. viewBox 480 x 240, road at y = 196.
 */

import { BOX_PILL, CAB_START, DISC } from "@/components/loading/truck-paths";

const ORANGE = "#F86B1B";
const font = { fontFamily: "var(--font-jakarta), system-ui, sans-serif", fontWeight: 800 } as const;

function Wheel({ name, x, y, hidden }: { name: string; x: number; y: number; hidden?: boolean }) {
  return (
    <g data-t={name} transform={`translate(${x} ${y})`} style={hidden ? { opacity: 0 } : undefined}>
      <path data-t="tyre" d={DISC} fill={ORANGE} stroke="rgba(255,255,255,0)" strokeWidth="2" />
      <text data-t="bigft" textAnchor="middle" y="10" fontSize="30" fill="#fff" style={font}>FT</text>
      <g data-t="spin">
        <circle data-t="hub" r="8" fill={ORANGE} style={{ opacity: 0 }} />
        <text data-t="smallft" textAnchor="middle" y="2.6" fontSize="7.5" fill="#fff" style={{ ...font, opacity: 0 }}>FT</text>
      </g>
    </g>
  );
}

export function TruckSvg() {
  return (
    <svg viewBox="0 0 480 240" className="truck-svg" overflow="visible" role="presentation" fill="none" strokeLinecap="round" strokeLinejoin="round">
      <defs>
        <linearGradient id="truck-window" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#DCEBF7" />
          <stop offset="1" stopColor="#7FA2C4" />
        </linearGradient>
        <radialGradient id="truck-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor={ORANGE} stopOpacity="0.55" />
          <stop offset="1" stopColor={ORANGE} stopOpacity="0" />
        </radialGradient>
        <radialGradient id="truck-beam" cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#FFE9A8" stopOpacity="0.9" />
          <stop offset="1" stopColor="#FFE9A8" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* road: draws itself from the centre outwards */}
      <g data-t="road" className="truck-road" strokeWidth="3">
        <line data-t="road-left" x1="240" y1="196" x2="-760" y2="196" pathLength="1" strokeDasharray="1" strokeDashoffset="1" />
        <line data-t="road-right" x1="240" y1="196" x2="1240" y2="196" pathLength="1" strokeDasharray="1" strokeDashoffset="1" />
      </g>

      {/* the whole truck drives away as one (this group is translated) */}
      <g data-t="drive">
        <g data-t="speed" className="truck-road" strokeWidth="3" style={{ opacity: 0 }}>
          <line x1="14" y1="84" x2="72" y2="84" />
          <line x1="2" y1="116" x2="78" y2="116" />
          <line x1="20" y1="148" x2="74" y2="148" />
          <line x1="8" y1="176" x2="68" y2="176" />
        </g>
        <g data-t="exhaust" style={{ opacity: 0 }}>
          <circle data-t="puff" cx="90" cy="180" r="5" className="truck-puff" />
          <circle data-t="puff" cx="90" cy="180" r="5" className="truck-puff" />
          <circle data-t="puff" cx="90" cy="180" r="5" className="truck-puff" />
        </g>

        <g data-t="body">
          {/* glow pulse behind the orange circle (logo phase) */}
          <circle data-t="logo-glow" cx="112" cy="120" r="74" fill="url(#truck-glow)" className="truck-logo-glow" />

          {/* cargo box: starts as the pill under the wordmark, morphs into the box */}
          <path data-t="cargo" d={BOX_PILL} fill={ORANGE} style={{ opacity: 0 }} />
          <path data-t="cargo-edge" d="M96 152H330V154A12 12 0 0 1 318 166H108A12 12 0 0 1 96 154Z" fill="#000" fillOpacity="0.2" stroke="none" style={{ opacity: 0 }} />

          {/* cab: grows out of the front of the box */}
          <path data-t="cab" d={CAB_START} className="truck-cab" style={{ opacity: 0 }} />
          <path data-t="window" d="M338 104H370L386 122H338Z" fill="url(#truck-window)" style={{ opacity: 0 }} />
          <rect data-t="mirror" x="322" y="108" width="8" height="16" rx="3" className="truck-cab" style={{ opacity: 0 }} />
          <circle data-t="beam" cx="398" cy="150" r="16" fill="url(#truck-beam)" style={{ opacity: 0 }} />
          <circle data-t="headlight" cx="396" cy="150" r="4" fill="#FFE08A" style={{ opacity: 0 }} />

          {/* wordmark: slides together, then is printed on the side of the box */}
          <g data-t="wordmark">
            <text data-t="w-freya" x="283" y="132" textAnchor="end" fontSize="44" fill={ORANGE} style={font}>Freya</text>
            <text data-t="w-trading" x="292" y="132" textAnchor="start" fontSize="44" className="truck-ink" style={font}>Trading</text>
          </g>

          {/* the FT circle: becomes the rear wheel, and splits off the front wheel */}
          <Wheel name="wheel-rear" x={112} y={120} />
          <Wheel name="wheel-front" x={112} y={120} hidden />
        </g>
      </g>
    </svg>
  );
}
