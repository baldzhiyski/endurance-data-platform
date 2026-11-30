import { Alert, Button, Skeleton } from '@mui/material';
import { type Source, useReport } from '../api/client';
import type { Period, PeriodSummary } from '../api/types';
import { duration, km, meters, periodLabel, rangeLabel, signedPercent } from '../lib/format';
import { ActivityDrawer } from '../features/report/ActivityDrawer';
import { ClimbChart } from '../features/report/ClimbChart';
import { HeroStats } from '../features/report/HeroStats';
import { Highlights } from '../features/report/Highlights';
import { LoadChart } from '../features/report/LoadChart';
import { PaceHeartRate } from '../features/report/PaceHeartRate';
import { SessionList } from '../features/report/SessionList';
import { SportBreakdown } from '../features/report/SportBreakdown';
import { SportMix } from '../features/report/SportMix';
import { TopBar } from '../features/report/TopBar';
import { TrainingCalendar } from '../features/report/TrainingCalendar';
import { VolumeChart } from '../features/report/VolumeChart';
import { WeeklyRhythm } from '../features/report/WeeklyRhythm';
import { WorkloadGauge } from '../features/report/WorkloadGauge';
import { StravaOutcome } from '../features/strava/StravaOutcome';
import { useUrlState } from './useUrlState';

/**
 * The dashboard. All state lives in the URL, for example
 *   /?period=month&start=2026-09-07&selected=2026-10-01&activity=1042
 * so every view can be bookmarked and the back button undoes a change.
 */
export function App() {
  const url = useUrlState();
  const period: Period = url.get('period') === 'month' ? 'month' : 'week';
  const source: Source = url.get('source') === 'strava' ? 'strava' : 'demo';
  const start = url.get('start');
  const end = url.get('end');
  const activityParam = url.get('activity');
  const activityId = activityParam && /^\d+$/.test(activityParam) ? Number(activityParam) : undefined;

  const report = useReport({ source, period, start, end });
  const periods = report.data?.periods ?? [];
  const timezone = report.data?.timezone ?? 'UTC';
  // The selected column, or the newest period when nothing (or something stale) is selected.
  const selected = periods.find((p) => p.start === url.get('selected')) ?? periods[0];
  // While a new filter loads, the old report stays on screen, dimmed.
  const refreshing = report.isFetching && report.isPlaceholderData;
  const open = (id: number) => url.update({ activity: String(id) });

  return (
    <>
      <TopBar
        source={source}
        period={period}
        range={{ start, end }}
        onSource={(value) => url.update({ source: value === 'demo' ? undefined : value, selected: undefined, activity: undefined })}
        // A new grouping or range makes the old selection meaningless, so it is cleared.
        onPeriod={(value) => url.update({ period: value, selected: undefined })}
        onRange={(range) => url.update({ start: range.start, end: range.end, selected: undefined })}
      />
      <main className="dashboard">
        {report.isPending && <LoadingLayout />}

        {report.error && (
          <Alert severity="error" action={<Button color="inherit" size="small" onClick={() => report.refetch()}>Retry</Button>}>
            {report.error.message}
          </Alert>
        )}

        {report.data && periods.length === 0 && (
          <Alert severity="info">
            {source === 'strava'
              ? 'No Strava activities here yet. Open the Strava menu at the top right and choose “Sync”.'
              : 'No training in this date range. Widen the dates or choose “All”.'}
          </Alert>
        )}

        {report.data && selected && (
          <div className={refreshing ? 'grid is-refreshing' : 'grid'} aria-busy={refreshing}>
            <div className="span-12"><HeroStats periods={periods} period={period} /></div>
            <div className="span-8"><LoadChart load={report.data.load} /></div>
            <div className="span-4"><WorkloadGauge workload={report.data.workload} /></div>
            <div className="span-12">
              <VolumeChart periods={periods} period={period} selected={selected.start} onSelect={(value) => url.update({ selected: value }, false)} />
            </div>
            <div className="span-5"><SportMix periods={periods} /></div>
            <div className="span-7"><WeeklyRhythm periods={periods} timezone={timezone} /></div>
            <div className="span-6"><PaceHeartRate periods={periods} timezone={timezone} onOpen={open} /></div>
            <div className="span-6"><ClimbChart periods={periods} timezone={timezone} /></div>
            <div className="span-12"><Highlights periods={periods} period={period} timezone={timezone} onOpen={open} /></div>
            <div className="span-12"><TrainingCalendar periods={periods} timezone={timezone} /></div>
            <div className="span-12"><SelectedPeriod summary={selected} period={period} /></div>
            <div className="span-7"><SportBreakdown summary={selected} title={`By sport, ${periodLabel(selected.start, period).toLowerCase()}`} /></div>
            <div className="span-5"><SessionList summary={selected} timezone={timezone} onOpen={open} /></div>
          </div>
        )}

        <StravaOutcome />
        <ActivityDrawer source={source} sourceId={activityId} timezone={timezone} onClose={() => url.update({ activity: undefined })} />
      </main>
    </>
  );
}

/**
 * The strip that opens the detail section: which week or month the tables
 * below describe, with its key numbers. Example: "Week of 23 Nov · 5 h 15 min
 * · −34 % on the week before".
 */
function SelectedPeriod({ summary, period }: { summary: PeriodSummary; period: Period }) {
  const distance = summary.sports.reduce((t, s) => t + (s.distance_meters ?? 0), 0);
  const climb = summary.sports.reduce((t, s) => t + (s.elevation_gain_meters ?? 0), 0);
  const change = summary.change_from_previous;
  return (
    <section className="selected" aria-label={`Selected ${period}`}>
      <div>
        <p className="panel__checkpoint">Selected {period} · {rangeLabel(summary.start, summary.end)}</p>
        <h2 className="selected__title">{periodLabel(summary.start, period)}</h2>
      </div>
      <dl className="selected__stats">
        <div><dt>Time</dt><dd>{duration(summary.moving_seconds)}</dd></div>
        <div><dt>Distance</dt><dd>{distance ? km(distance) : '–'}</dd></div>
        <div><dt>Climbed</dt><dd>{climb ? meters(climb) : '–'}</dd></div>
        <div>
          <dt>Change</dt>
          <dd>{change === null ? '–' : <><span aria-hidden="true">{change > 0 ? '↑ ' : change < 0 ? '↓ ' : ''}</span>{signedPercent(change)}</>}</dd>
        </div>
      </dl>
    </section>
  );
}

/** Placeholder shapes for the first load only; later loads keep the old report on screen. */
function LoadingLayout() {
  return (
    <div className="grid" aria-label="Loading report">
      <div className="span-12"><Skeleton variant="rounded" height={300} /></div>
      <div className="span-8"><Skeleton variant="rounded" height={340} /></div>
      <div className="span-4"><Skeleton variant="rounded" height={340} /></div>
      <div className="span-12"><Skeleton variant="rounded" height={380} /></div>
    </div>
  );
}
