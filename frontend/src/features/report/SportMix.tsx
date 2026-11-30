import type { PeriodSummary } from '../../api/types';
import { duration, km } from '../../lib/format';
import { Panel } from './Panel';
import { orderSports, sportInfo } from './sports';

type Row = { sport: string; seconds: number; sessions: number; meters: number | null };

/**
 * How the training time splits between sports over the whole range, as one
 * tall bar cut into parts, plus a line per sport. Example, the demo season:
 * trail run 28 %, run 27 %, ride 26 %, and four smaller sports.
 */
export function SportMix({ periods }: { periods: PeriodSummary[] }) {
  const bySport = new Map<string, Row>();
  for (const s of periods.flatMap((p) => p.sports)) {
    const row = bySport.get(s.sport) ?? { sport: s.sport, seconds: 0, sessions: 0, meters: null };
    row.seconds += s.moving_seconds;
    row.sessions += s.sessions;
    if (s.distance_meters !== null) row.meters = (row.meters ?? 0) + s.distance_meters;
    bySport.set(s.sport, row);
  }
  const total = [...bySport.values()].reduce((sum, r) => sum + r.seconds, 0);
  // Blocks keep the fixed sport order so colours sit in the validated sequence.
  const blocks = orderSports(bySport.keys()).map((sport) => bySport.get(sport)!).filter((r) => r.seconds > 0);
  const byTime = [...blocks].sort((a, b) => b.seconds - a.seconds);

  return (
    <Panel id="mix" checkpoint="CP 04 · Mix" title="Where the hours went" subtitle={`${duration(total)} across ${blocks.length} sports`}>
      <div className="segmented" role="img" aria-label={byTime.map((r) => `${sportInfo(r.sport).label} ${Math.round((r.seconds / total) * 100)} %`).join(', ')}>
        {blocks.map((r) => {
          const share = r.seconds / total;
          return (
            <span key={r.sport} className="segmented__part" style={{ flexGrow: share, background: sportInfo(r.sport).color }} title={`${sportInfo(r.sport).label}: ${duration(r.seconds)}`}>
              {/* Print the share only where it fits comfortably (about 9 % of the width). */}
              {share >= 0.09 && <span className="segmented__label">{Math.round(share * 100)} %</span>}
            </span>
          );
        })}
      </div>
      <ul className="mix-list">
        {byTime.map((r) => (
          <li key={r.sport}>
            <i className="swatch" style={{ background: sportInfo(r.sport).color }} />
            <span className="mix-list__name">{sportInfo(r.sport).label}</span>
            <span className="mix-list__value">{duration(r.seconds)}</span>
            <span className="mix-list__meta">{r.sessions} {r.sessions === 1 ? 'session' : 'sessions'}{r.meters ? ` · ${km(r.meters)}` : ''}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
