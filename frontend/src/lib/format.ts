const dayMonth = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
const monthYear = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' });
const monthOnly = new Intl.DateTimeFormat('en-GB', { month: 'short', timeZone: 'UTC' });
const integer = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });
const oneDecimal = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 1 });

/** "2026-10-26" is a calendar date, not an instant: read and format it in UTC so it never shifts. */
export const fromIsoDate = (iso: string) => new Date(`${iso}T00:00:00Z`);

export function periodLabel(start: string, period: 'week' | 'month', short = false) {
  const date = fromIsoDate(start);
  if (period === 'month') return (short ? monthOnly : monthYear).format(date);
  return short ? dayMonth.format(date) : `Week of ${dayMonth.format(date)}`;
}

export function rangeLabel(start: string, end: string) {
  return `${dayMonth.format(fromIsoDate(start))} – ${dayMonth.format(fromIsoDate(end))}`;
}

export function duration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.round((seconds % 3600) / 60);
  if (hours === 0) return `${minutes} min`;
  return minutes === 0 ? `${hours} h` : `${hours} h ${minutes} min`;
}

export const hours = (seconds: number) => `${oneDecimal.format(seconds / 3600)} h`;
export const km = (meters: number) => `${oneDecimal.format(meters / 1000)} km`;
export const meters = (value: number) => `${integer.format(value)} m`;
export const bpm = (value: number) => `${integer.format(value)} bpm`;

export function signedPercent(fraction: number) {
  const value = Math.round(fraction * 100);
  return `${value > 0 ? '+' : value < 0 ? '−' : '±'}${Math.abs(value)} %`;
}

function minutesSeconds(totalSeconds: number) {
  const rounded = Math.round(totalSeconds);
  return `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, '0')}`;
}

/** The figure an athlete of that sport reads: pace on foot and in water, speed on wheels. */
export function effort(sport: string, pacePerKm: number | null, speed: number | null) {
  if (/swim/.test(sport) && pacePerKm) return `${minutesSeconds(pacePerKm / 10)} /100 m`;
  if (/run|walk|hike/.test(sport) && pacePerKm) return `${minutesSeconds(pacePerKm)} /km`;
  if (speed) return `${oneDecimal.format(speed * 3.6)} km/h`;
  return undefined;
}

/** The calendar day an instant falls on in `timeZone`, as YYYY-MM-DD. */
export function localIsoDate(instant: string, timeZone: string) {
  return new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .format(new Date(instant));
}

export function dateTime(instant: string, timeZone: string) {
  return new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone })
    .format(new Date(instant));
}

export function weekday(instant: string, timeZone: string) {
  return new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone })
    .format(new Date(instant));
}
