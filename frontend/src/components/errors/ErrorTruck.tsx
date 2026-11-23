/**
 * The line-art delivery truck from the home loader (same paths), driving in from the left and stopping at `stopAt` on the route.
 * The orange route is drawn behind it; the rest of the road is dotted and ends at a faint dotted destination circle.
 */
export function ErrorTruck({ stopAt }: { stopAt: number }) {
  return (
    <div className="er-scene" aria-hidden="true">
      <svg viewBox="0 0 560 84" preserveAspectRatio="xMidYMid meet">
        <path className="er-route" d="M0 74 H560" />
        <path className="er-route-done" pathLength={1} d={`M0 74 H${stopAt}`} />
        <g transform={`translate(${stopAt - 112},14)`}>
          <g className="er-truck">
            <g transform="translate(0,6)">
              <path className="s" d="M8 44 V14 a4 4 0 0 1 4-4 H70 a2 2 0 0 1 2 2 V44" />
              <path className="s" d="M72 20 H92 a4 4 0 0 1 3.2 1.6 L105 34.5 a4 4 0 0 1 .8 2.4 V42 a2 2 0 0 1-2 2 H102" />
              <path className="s" d="M78 25 H90 L97 34 H78 Z" />
              <path className="s" d="M8 44 H17 M33 44 H83 M99 44 H102" />
              <path className="s" d="M18 32 H38 M18 37 H30" />
              <circle cx="62" cy="18" r="2.2" fill="#F86B1B" />
              <g className="er-wheel"><circle className="s" cx="25" cy="45" r="6.5" /><path className="s" d="M25 41.5V48.5" /></g>
              <g className="er-wheel"><circle className="s" cx="91" cy="45" r="6.5" /><path className="s" d="M91 41.5V48.5" /></g>
            </g>
          </g>
        </g>
        <g transform="translate(480,46)">
          <circle r="5" cx="10" cy="28" fill="none" stroke="var(--muted)" strokeWidth="1.4" strokeDasharray="2 3" opacity="0.6" />
        </g>
      </svg>
    </div>
  );
}
