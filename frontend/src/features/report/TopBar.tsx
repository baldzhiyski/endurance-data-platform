import { TextField, ToggleButton, ToggleButtonGroup } from '@mui/material';
import type { Period } from '../../api/types';

export type Range = { start?: string; end?: string };

type Props = {
  period: Period;
  range: Range;
  timezone: string | undefined;
  onPeriod: (period: Period) => void;
  onRange: (range: Range) => void;
};

// Quick ranges, counted back from today in whole weeks. Example on Monday
// 30 Nov 2026: "12 weeks" starts on Monday 7 Sep and has no end date.
const PRESETS = [
  { key: '4w', label: '4 weeks', weeks: 4 },
  { key: '12w', label: '12 weeks', weeks: 12 },
  { key: '26w', label: '26 weeks', weeks: 26 },
  { key: 'all', label: 'All', weeks: undefined },
] as const;

/**
 * The sticky bar at the top: brand on the left, then every filter in one row.
 * All panels below show the same slice, so their numbers always agree.
 */
export function TopBar({ period, range, timezone, onPeriod, onRange }: Props) {
  const presetStarts = Object.fromEntries(
    PRESETS.map((p) => [p.key, p.weeks === undefined ? undefined : mondayWeeksAgo(p.weeks - 1)]),
  );
  const active = range.end ? undefined : PRESETS.find((p) => presetStarts[p.key] === range.start)?.key;

  return (
    <div className="topbar">
      <div className="topbar__inner">
        <a className="brand" href="/" aria-label="Endurance Data Platform, home">
          <img src="/favicon.svg" alt="" width={30} height={30} />
          <span>Endurance<span className="brand__thin"> Data Platform</span></span>
        </a>
        <div className="filters" role="search" aria-label="Report filters">
          <ToggleButtonGroup size="small" exclusive value={period} onChange={(_, v: Period | null) => v && onPeriod(v)} aria-label="Group by">
            <ToggleButton value="week">Weeks</ToggleButton>
            <ToggleButton value="month">Months</ToggleButton>
          </ToggleButtonGroup>
          <div className="presets" role="group" aria-label="Date range">
            {PRESETS.map((p) => (
              <button
                key={p.key}
                type="button"
                className={active === p.key ? 'preset is-active' : 'preset'}
                aria-pressed={active === p.key}
                onClick={() => onRange({ start: presetStarts[p.key] })}
              >
                {p.label}
              </button>
            ))}
          </div>
          <TextField
            size="small"
            type="date"
            label="From"
            value={range.start ?? ''}
            onChange={(e) => onRange({ ...range, start: e.target.value || undefined })}
            slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: range.end } }}
          />
          <TextField
            size="small"
            type="date"
            label="To"
            value={range.end ?? ''}
            onChange={(e) => onRange({ ...range, end: e.target.value || undefined })}
            slotProps={{ inputLabel: { shrink: true }, htmlInput: { min: range.start } }}
          />
          {timezone && <span className="timezone">{timezone.replace('_', ' ')}</span>}
        </div>
      </div>
    </div>
  );
}

/** The Monday `weeks` weeks before this week's Monday, as YYYY-MM-DD in local time. */
function mondayWeeksAgo(weeks: number) {
  const today = new Date();
  const monday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - ((today.getDay() + 6) % 7) - weeks * 7);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${monday.getFullYear()}-${pad(monday.getMonth() + 1)}-${pad(monday.getDate())}`;
}
