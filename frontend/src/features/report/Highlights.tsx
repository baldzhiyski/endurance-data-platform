import type { Activity, Period, PeriodSummary } from '../../api/types';
import { duration, km, meters, periodLabel, weekday } from '../../lib/format';
import { Panel } from './Panel';
import { sportInfo } from './sports';

type Props = { periods: PeriodSummary[]; period: Period; timezone: string; onOpen: (id: number) => void };

/**
 * Personal bests inside the selected range, each one clickable. "Fastest run"
 * only counts runs of at least 5 km, so a short sprint does not win.
 * Example: longest session = the 4 h 05 min trail race.
 */
export function Highlights({ periods, period, timezone, onOpen }: Props) {
  const all = periods.flatMap((p) => p.activities);
  const best = (score: (a: Activity) => number | null) =>
    all.reduce<{ a: Activity; s: number } | undefined>((top, a) => {
      const s = score(a);
      return s !== null && (!top || s > top.s) ? { a, s } : top;
    }, undefined)?.a;

  const longest = best((a) => a.moving_seconds);
  const farthest = best((a) => a.distance_meters);
  const highest = best((a) => a.elevation_gain);
  const fastest = best((a) => (a.sport === 'run' && (a.distance_meters ?? 0) >= 5000 ? a.distance_meters! / a.moving_seconds : null));
  const biggestPeriod = [...periods].sort((a, b) => b.moving_seconds - a.moving_seconds)[0];

  const cards = [
    longest && { key: 'long', label: 'Longest session', value: duration(longest.moving_seconds), a: longest },
    farthest && { key: 'far', label: 'Farthest', value: km(farthest.distance_meters ?? 0), a: farthest },
    highest && { key: 'high', label: 'Biggest climb', value: meters(highest.elevation_gain ?? 0), a: highest },
    fastest && { key: 'fast', label: 'Fastest run (5 km+)', value: pace(fastest), a: fastest },
  ].filter(Boolean) as { key: string; label: string; value: string; a: Activity }[];

  return (
    <Panel id="highlights" checkpoint="CP 08 · Highlights" title="Best of this range">
      <div className="highlights">
        {cards.map((c) => (
          <button key={c.key} type="button" className="highlight" onClick={() => onOpen(c.a.source_id)}>
            <span className="highlight__label">{c.label}</span>
            <span className="highlight__value">{c.value}</span>
            <span className="highlight__meta">
              <i className="swatch" style={{ background: sportInfo(c.a.sport).color }} />
              {sportInfo(c.a.sport).label} · {weekday(c.a.started_at, timezone)}
            </span>
          </button>
        ))}
        {biggestPeriod && (
          <div className="highlight highlight--static">
            <span className="highlight__label">Biggest {period}</span>
            <span className="highlight__value">{duration(biggestPeriod.moving_seconds)}</span>
            <span className="highlight__meta">{periodLabel(biggestPeriod.start, period)}</span>
          </div>
        )}
      </div>
    </Panel>
  );
}

function pace(a: Activity) {
  const seconds = a.moving_seconds / ((a.distance_meters ?? 1) / 1000);
  return `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, '0')} /km`;
}
