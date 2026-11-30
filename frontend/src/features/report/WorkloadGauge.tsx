import { Paper, Typography } from '@mui/material';
import type { Workload } from '../../api/types';
import { fromIsoDate } from '../../lib/format';

const SCALE_MAX = 2; // the meter shows ratios from 0 to 2; higher values pin to the end

// Zones as coaches commonly read the acute:chronic ratio. Status colours are
// reserved for state and always come with an icon and a label.
const ZONES = [
  { below: 0.8, label: 'Below your usual load', icon: '↓', color: '#8a9696' },
  { below: 1.3, label: 'Steady build', icon: '✓', color: '#0aac23' },
  { below: 1.5, label: 'Building fast', icon: '!', color: '#fbb315' },
  { below: Infinity, label: 'Load spike', icon: '▲', color: '#dc3c3d' },
];

const asOfFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });

/**
 * Last 7 days of training against the average week of the last 28 days.
 * Example: 6 h this week after 20 h in four weeks is 6 / 5 = 1.2, a steady build.
 */
export function WorkloadGauge({ workload }: { workload: Workload | null }) {
  const ratio = workload?.acute_chronic_ratio ?? null;
  const zone = ratio === null ? undefined : ZONES.find((z) => ratio < z.below);

  return (
    <Paper component="section" variant="outlined" className="panel workload" aria-labelledby="workload-heading">
      <Typography component="h2" variant="overline" color="primary" id="workload-heading">Workload ratio</Typography>
      {ratio === null || zone === undefined || workload === null ? (
        <Typography color="text.secondary">Not enough training in the last 28 days to compare.</Typography>
      ) : (
        <>
          <p className="hero-figure hero-figure--small">{ratio.toFixed(2)}</p>
          <p className="status">
            <span className="status__icon" style={{ background: zone.color }} aria-hidden="true">{zone.icon}</span>
            {zone.label}
          </p>
          <div className="meter" role="meter" aria-valuemin={0} aria-valuemax={SCALE_MAX} aria-valuenow={ratio} aria-label="Acute to chronic workload ratio">
            {ZONES.slice(0, -1).map((z) => (
              <i key={z.below} className="meter__mark" style={{ left: `${(z.below / SCALE_MAX) * 100}%` }} />
            ))}
            <span className="meter__fill" style={{ width: `${Math.min(ratio / SCALE_MAX, 1) * 100}%`, background: zone.color }} />
          </div>
          <div className="meter__scale" aria-hidden="true">
            {[0, 0.8, 1.3, 1.5, SCALE_MAX].map((value) => (
              <span key={value} style={{ left: `${(value / SCALE_MAX) * 100}%` }}>
                {value === SCALE_MAX ? `${value}+` : value}
              </span>
            ))}
          </div>
          <Typography variant="body2" color="text.secondary">
            Last 7 days against your average week of the last 28, up to {asOfFormat.format(fromIsoDate(workload.as_of))}.
          </Typography>
        </>
      )}
    </Paper>
  );
}
