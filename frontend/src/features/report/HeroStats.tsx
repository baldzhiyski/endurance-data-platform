import type { Period, PeriodSummary } from '../../api/types';
import { useCountUp } from '../charts/motion';
import { Sparkline } from '../charts/Sparkline';
import { ContourArt } from './ContourArt';

type Props = { periods: PeriodSummary[]; period: Period };

const integer = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });

/**
 * The opening band: four large totals for the whole range, each with a small
 * trend line of the same measure per week or month. Example, the 26-week demo season:
 * 197 h, 2,592 km, 38,231 m climbed, 154 sessions.
 */
export function HeroStats({ periods, period }: Props) {
  const oldestFirst = [...periods].reverse();
  const sum = (pick: (p: PeriodSummary) => number) => periods.reduce((total, p) => total + pick(p), 0);
  const perPeriod = (pick: (p: PeriodSummary) => number) => oldestFirst.map(pick);

  const distance = (p: PeriodSummary) => p.sports.reduce((t, s) => t + (s.distance_meters ?? 0), 0) / 1000;
  const climb = (p: PeriodSummary) => p.sports.reduce((t, s) => t + (s.elevation_gain_meters ?? 0), 0);
  const sessions = (p: PeriodSummary) => p.activities.length;
  const hoursOf = (p: PeriodSummary) => p.moving_seconds / 3600;

  const first = periods[periods.length - 1]?.start;
  const last = periods[0]?.end;

  return (
    <section className="hero" aria-labelledby="hero-title">
      <ContourArt />
      <div className="hero__copy">
        <p className="hero__kicker">Training review</p>
        <h1 className="hero__title" id="hero-title">
          {periods.length} {period === 'week' ? 'weeks' : 'months'} <span>in motion</span>
        </h1>
        {first && last && <p className="hero__range">{longDate(first)} – {longDate(last)}</p>}
      </div>
      <dl className="hero__stats">
        <HeroStat label="Training time" value={sum(hoursOf)} unit="h" trend={perPeriod(hoursOf)} />
        <HeroStat label="Distance" value={sum(distance)} unit="km" trend={perPeriod(distance)} />
        <HeroStat label="Climbed" value={sum(climb)} unit="m" trend={perPeriod(climb)} />
        <HeroStat label="Sessions" value={sum(sessions)} unit="" trend={perPeriod(sessions)} />
      </dl>
    </section>
  );
}

function HeroStat({ label, value, unit, trend }: { label: string; value: number; unit: string; trend: number[] }) {
  const shown = useCountUp(value);
  return (
    <div className="hero-stat">
      <dt>{label}</dt>
      <dd>
        <span className="hero-stat__value">{integer.format(shown)}</span>
        {unit && <span className="hero-stat__unit">{unit}</span>}
      </dd>
      <Sparkline values={trend} />
    </div>
  );
}

const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const longDate = (iso: string) => dateFormat.format(new Date(`${iso}T00:00:00Z`));
