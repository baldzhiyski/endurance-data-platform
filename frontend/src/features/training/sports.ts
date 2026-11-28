export const sports = {
  run: { label: 'Run', color: '#c5ee78' },
  trail_run: { label: 'Trail run', color: '#55c9ad' },
  ride: { label: 'Ride', color: '#89b1f8' },
  swim: { label: 'Swim', color: '#78d7e3' },
  strength: { label: 'Strength', color: '#f2ad71' },
  other: { label: 'Other', color: '#c5baf4' },
};

export type Sport = keyof typeof sports;
export const sportKeys = Object.keys(sports) as Sport[];

// The API sends `sport` as a plain string, so a sport the UI does not know yet
// falls back to "Other" instead of crashing the page.
export function sportInfo(sport: string) {
  return sport in sports ? sports[sport as Sport] : sports.other;
}
