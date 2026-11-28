import type { TrainingWeek } from '../api/types';

export const weekDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
export const distanceFormat = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 });

export function total(week: TrainingWeek) {
  return Object.values(week.seconds_by_sport).reduce((sum, seconds) => sum + seconds, 0);
}

export function duration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const remainder = seconds % 60;
  const chunks = [hours && `${hours} h`, minutes && `${minutes} min`, remainder && `${remainder} s`];
  return chunks.filter(Boolean).join(' ') || '0 min';
}
