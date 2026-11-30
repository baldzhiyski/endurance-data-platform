import { Button, Chip, TextField, ToggleButton, ToggleButtonGroup } from '@mui/material';
import type { Period } from '../../api/types';

type Props = {
  period: Period;
  start: string | undefined;
  end: string | undefined;
  timezone: string | undefined;
  onChange: (changes: { period?: Period; start?: string; end?: string }) => void;
  onReset: () => void;
};

/**
 * The one row of filters above everything else. Every panel below shows the
 * same slice, so the numbers always agree. Dates are calendar days in the
 * report's timezone, and both ends are included.
 */
export function FilterBar({ period, start, end, timezone, onChange, onReset }: Props) {
  const filtered = Boolean(start || end);
  return (
    <div className="filter-bar" role="search" aria-label="Report filters">
      <ToggleButtonGroup
        size="small"
        exclusive
        value={period}
        onChange={(_, value: Period | null) => value && onChange({ period: value })}
        aria-label="Group by"
      >
        <ToggleButton value="week">Weeks</ToggleButton>
        <ToggleButton value="month">Months</ToggleButton>
      </ToggleButtonGroup>
      <TextField
        size="small"
        type="date"
        label="From"
        value={start ?? ''}
        onChange={(event) => onChange({ start: event.target.value || undefined })}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: { max: end } }}
      />
      <TextField
        size="small"
        type="date"
        label="To"
        value={end ?? ''}
        onChange={(event) => onChange({ end: event.target.value || undefined })}
        slotProps={{ inputLabel: { shrink: true }, htmlInput: { min: start } }}
      />
      {filtered && <Button size="small" onClick={onReset}>All dates</Button>}
      <span className="filter-bar__spacer" />
      {timezone && <Chip size="small" variant="outlined" label={timezone.replace('_', ' ')} />}
      <Chip size="small" variant="outlined" color="primary" label="Synthetic data" />
    </div>
  );
}
