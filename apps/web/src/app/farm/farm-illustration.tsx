type Action = "tileBuy" | "dealerStock" | "tileRent" | "tileCommunity";

function Wheel({ x, radius }: { x: number; radius: number }) {
  return (
    <g transform={`translate(${x} ${75 - radius}) scale(${radius / 20})`}>
      <circle r="19" className="fill-accent-950 stroke-accent-950" strokeWidth="4" strokeDasharray="5 3" />
      <circle r="12" className="fill-accent-50 stroke-accent-700" strokeWidth="2" />
      <circle r="7" fill="currentColor" />
      <circle r="3" className="fill-accent-950" />
    </g>
  );
}

function Tractor() {
  return (
    <g className="text-chart-3-active">
      <path d="M32 55h70v9H32zM80 47V23h-5v-4h9v28" className="fill-accent-950" />
      <path d="M28 45l3-28h28l8 29" className="fill-chart-4 stroke-accent-950" strokeWidth="4" />
      <path d="M46 19v25m-12-7h9v6" fill="none" className="stroke-accent-950" strokeWidth="3" />
      <path d="M28 11h33l5 7H24zM18 43q17-18 38-2l44 1q7 0 7 7v7H18z" fill="currentColor" />
      <path d="M62 49h23m-60-35h33" className="stroke-accent-50" strokeWidth="2" />
      <path d="M95 44h12v11H95z" className="fill-accent-950" />
      <path d="M98 45h9v4h-9z" className="fill-chart-8" />
      <Wheel x={37} radius={20} />
      <Wheel x={93} radius={13} />
    </g>
  );
}

function Store() {
  return (
    <g>
      <path d="M18 29h84v45H18z" className="fill-accent-100" />
      <path d="M25 42h47v32H25zM79 42h16v32H79z" className="fill-accent-900" />
      <path d="M82 45h10v20H82z" className="fill-chart-4" />
      <path d="M12 20L60 6l48 14v6H12z" className="fill-accent-700" />
      <path d="M15 25h90l5 11H10z" className="fill-accent-50" />
      {[10, 30, 50, 70, 90].map(x => <path key={x} d={`M${x} 36l${(60-x)/10} -11h9l${(x-50)/10} 11q-5 9-10 0`} className="fill-accent-500" />)}
      <g transform="translate(19 38) scale(.49)"><Tractor /></g>
    </g>
  );
}

function Cultivator() {
  return (
    <g strokeLinecap="round" strokeLinejoin="round" fill="none">
      {[22, 41, 60, 79, 98].map(x => (
        <g key={x} transform={`translate(${x} 0)`}>
          <path d="M0 42q12 15-3 26" className="stroke-accent-950" strokeWidth="5" />
          <path d="M-11 73l7-11 9 5z" className="fill-accent-800" />
        </g>
      ))}
      <path d="M16 45l12-14h65l11 14z" className="stroke-status-orange-text" strokeWidth="7" />
      <path d="M15 43h90M35 43l25-30 24 30M60 13v18" className="stroke-chart-8-active" strokeWidth="7" />
      <circle cx="60" cy="13" r="5" className="fill-accent-950" />
      {[22, 41, 60, 79, 98].map(x => <circle key={x} cx={x} cy="43" r="2" className="fill-accent-950" />)}
    </g>
  );
}

function Community() {
  return (
    <g>
      {[35, 84].map(x => (
        <g key={x} transform={`translate(${x} 0)`}>
          <path d="M-21 73v-6a21 18 0 0 1 42 0v6" className={x === 35 ? "fill-chart-4-active" : "fill-accent-600"} />
          <circle cy="39" r="13" className="fill-accent-50" />
          <circle cy="39" r="13" className="fill-chart-8/30" />
          <path d="M-14 40q-4-20 17-17 13 0 11 17l-8-7q-9 6-20 7" className="fill-accent-950" />
          <path d="M-5 42v1m10-1v1m-8 4q3 3 6 0" className="stroke-accent-950" strokeWidth="2" fill="none" strokeLinecap="round" />
        </g>
      ))}
      <path d="M43 9q0-5 6-5h22q6 0 6 5v11q0 5-6 5H58l-9 7v-7q-6 0-6-5z" className="fill-accent-700" />
      {[52, 60, 68].map(x => <circle key={x} cx={x} cy="15" r="2" className="fill-accent-50" />)}
    </g>
  );
}

const scenes = { tileBuy: Tractor, dealerStock: Store, tileRent: Cultivator, tileCommunity: Community };

export function FarmIllustration({ action }: { action: Action }) {
  const Scene = scenes[action];
  return (
    <svg aria-hidden="true" viewBox="0 0 120 84" className="h-20 w-full max-w-32 sm:h-24 motion-safe:transition-transform motion-safe:group-hover:scale-105">
      <circle cx="60" cy="42" r="40" className="fill-accent-100/65" />
      <ellipse cx="60" cy="74" rx="51" ry="5" className="fill-text-primary/15" />
      <Scene />
    </svg>
  );
}
