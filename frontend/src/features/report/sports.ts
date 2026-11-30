// Sport identity colours. The slots are the validated categorical palette, dark
// steps, checked against the #192223 card surface for colour-vision deficiency
// separation, normal-vision separation and contrast. A colour belongs to a
// sport, never to its rank, so a filter never repaints the sports that remain.
const slots = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];

const known: Record<string, { label: string; slot: number }> = {
  run: { label: 'Run', slot: 0 },
  ride: { label: 'Ride', slot: 1 },
  trail_run: { label: 'Trail run', slot: 2 },
  swim: { label: 'Swim', slot: 3 },
  strength: { label: 'Strength', slot: 4 },
};
// Sports without a curated slot share the last three, picked by name so the
// same sport always gets the same colour. "other" is a neutral grey.
const openSlots = [5, 6, 7];
const neutral = '#8a9696';

function labelFromSlug(slug: string) {
  const words = slug.split('_').filter(Boolean).join(' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function slotFor(slug: string) {
  let hash = 0;
  for (const char of slug) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return openSlots[hash % openSlots.length];
}

export function sportInfo(sport: string) {
  if (sport === 'other') return { label: 'Other', color: neutral, order: 99 };
  const entry = known[sport];
  if (entry) return { label: entry.label, color: slots[entry.slot], order: entry.slot };
  const slot = slotFor(sport);
  return { label: labelFromSlug(sport), color: slots[slot], order: slot };
}

/** Stable stacking order: palette slot first, then name. */
export function orderSports(sports: Iterable<string>) {
  return [...new Set(sports)].sort((a, b) => sportInfo(a).order - sportInfo(b).order || a.localeCompare(b));
}
