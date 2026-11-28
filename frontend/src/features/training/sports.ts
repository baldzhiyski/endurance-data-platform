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
