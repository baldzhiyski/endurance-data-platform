// Curated look for the sports we know. Any other sport the API sends is still
// shown: it gets a label from its slug and a stable colour from its name.
const knownSports: Record<string, { label: string; color: string }> = {
  run: { label: 'Run', color: '#c5ee78' },
  trail_run: { label: 'Trail run', color: '#55c9ad' },
  ride: { label: 'Ride', color: '#89b1f8' },
  swim: { label: 'Swim', color: '#78d7e3' },
  strength: { label: 'Strength', color: '#f2ad71' },
  other: { label: 'Other', color: '#c5baf4' },
};

const knownOrder = Object.keys(knownSports);

function labelFromSlug(slug: string) {
  const words = slug.split('_').filter(Boolean).join(' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function colorFromSlug(slug: string) {
  let hash = 0;
  for (const char of slug) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return `hsl(${hash % 360} 62% 70%)`;
}

export function sportInfo(sport: string) {
  return knownSports[sport] ?? { label: labelFromSlug(sport), color: colorFromSlug(sport) };
}

// Known sports first in their usual order, then the rest alphabetically.
export function orderSports(sports: Iterable<string>) {
  const rank = (sport: string) => (knownOrder.includes(sport) ? knownOrder.indexOf(sport) : knownOrder.length);
  return [...new Set(sports)].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
}
