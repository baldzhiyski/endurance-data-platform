import type { Workload } from '../../api/types';
import { fromIsoDate } from '../../lib/format';
import { useCountUp } from '../charts/motion';
import { Panel } from './Panel';

const SCALE_MAX = 2; // the dial shows ratios from 0 to 2; higher values pin to the end

// Zones as coaches commonly read the acute:chronic ratio. Status colours are
// reserved for state and always come with an icon and a label.
const ZONES = [
  { from: 0, to: 0.8, label: 'Below your usual load', icon: '↓', color: '#8a9696' },
  { from: 0.8, to: 1.3, label: 'Steady build', icon: '✓', color: '#0aac23' },
  { from: 1.3, to: 1.5, label: 'Building fast', icon: '!', color: '#fbb315' },
  { from: 1.5, to: SCALE_MAX, label: 'Load spike', icon: '▲', color: '#dc3c3d' },
];

const asOfFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });

// Dial geometry: a half circle from the left (ratio 0) to the right (ratio 2).
const CX = 110;
const CY = 108;
const R = 88;

/** Point on the half circle for a ratio. 0 is the far left, 2 the far right. */
function polar(ratio: number, radius = R) {
  const angle = Math.PI * (1 - Math.min(ratio, SCALE_MAX) / SCALE_MAX);
  return { x: CX + radius * Math.cos(angle), y: CY - radius * Math.sin(angle) };
}

function arc(from: number, to: number) {
  const a = polar(from);
  const b = polar(to);
  return `M${a.x},${a.y} A${R},${R} 0 0 1 ${b.x},${b.y}`;
}

/**
 * Last 7 days of training against the average week of the last 28 days, as a
 * dial. Example: 6 h this week after 20 h in four weeks is 6 / 5 = 1.2, in the
 * green "steady build" zone.
 */
export function WorkloadGauge({ workload }: { workload: Workload | null }) {
  const ratio = workload?.acute_chronic_ratio ?? null;
  const shown = useCountUp(ratio ?? 0);
  const zone = ratio === null ? undefined : ZONES.find((z) => ratio < z.to) ?? ZONES[ZONES.length - 1];
  const needle = polar(shown, R - 26);

  return (
    <Panel id="workload" checkpoint="CP 02 · Readiness" title="Workload ratio" className="panel--gauge">
      {ratio === null || zone === undefined || workload === null ? (
        <p className="panel__subtitle">Not enough training in the last 28 days to compare.</p>
      ) : (
        <>
          <svg className="gauge" viewBox="0 0 220 128" role="meter" aria-valuemin={0} aria-valuemax={SCALE_MAX} aria-valuenow={ratio} aria-label={`Workload ratio ${ratio.toFixed(2)}, ${zone.label}`}>
            {ZONES.map((z) => (
              <path key={z.label} d={arc(z.from, z.to)} stroke={z.color} strokeOpacity={z === zone ? 1 : 0.28} strokeWidth={14} fill="none" />
            ))}
            {/* Thin surface-coloured cuts between the zones. */}
            {[0.8, 1.3, 1.5].map((v) => {
              const a = polar(v, R - 10);
              const b = polar(v, R + 10);
              return <line key={v} x1={a.x} y1={a.y} x2={b.x} y2={b.y} className="gauge__cut" />;
            })}
            <line x1={CX} y1={CY} x2={needle.x} y2={needle.y} className="gauge__needle" />
            <circle cx={CX} cy={CY} r={6} className="gauge__hub" />
          </svg>
          <p className="gauge__value">{shown.toFixed(2)}</p>
          <p className="status">
            <span className="status__icon" style={{ background: zone.color }} aria-hidden="true">{zone.icon}</span>
            {zone.label}
          </p>
          <p className="panel__subtitle">
            Last 7 days against your average week of the last 28, up to {asOfFormat.format(fromIsoDate(workload.as_of))}.
          </p>
        </>
      )}
    </Panel>
  );
}
