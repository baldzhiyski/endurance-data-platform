// Sport identity colours. The slots are the validated categorical palette, dark
// steps, checked against the card surface for colour-vision deficiency
// separation, normal-vision separation and contrast. A colour belongs to a
// sport, never to its rank, so a filter never repaints the sports that remain.
const slots = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];

// The eight common sports get one slot each. Example: yoga is always green.
const known: Record<string, { label: string; slot: number }> = {
  run: { label: 'Run', slot: 0 },
  ride: { label: 'Ride', slot: 1 },
  trail_run: { label: 'Trail run', slot: 2 },
  swim: { label: 'Swim', slot: 3 },
  strength: { label: 'Strength', slot: 4 },
  yoga: { label: 'Yoga', slot: 5 },
  hike: { label: 'Hike', slot: 6 },
  walk: { label: 'Walk', slot: 7 },
};

// Any other sport keeps its own name but shares a neutral grey. A ninth hue
// would be too close to one of the eight to tell apart.
const neutral = '#8a9696';

function labelFromSlug(slug: string) {
  const words = slug.split('_').filter(Boolean).join(' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function sportInfo(sport: string) {
  const entry = known[sport];
  if (entry) return { label: entry.label, color: slots[entry.slot], order: entry.slot };
  return { label: sport === 'other' ? 'Other' : labelFromSlug(sport), color: neutral, order: 99 };
}

/** Stable order for stacks and legends: palette slot first, then name. */
export function orderSports(sports: Iterable<string>) {
  return [...new Set(sports)].sort((a, b) => sportInfo(a).order - sportInfo(b).order || a.localeCompare(b));
}
