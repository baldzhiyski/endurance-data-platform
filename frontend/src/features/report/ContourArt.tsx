/**
 * Decorative contour lines, like a trail map's height lines, generated in code.
 * Each ring is a circle whose radius wobbles with two sine waves, so the rings
 * look like terrain but are the same on every render. Purely visual: hidden
 * from screen readers.
 */
export function ContourArt() {
  const rings = [
    ...contourRings(560, 120, 9, 0.4),
    ...contourRings(860, 40, 6, 2.1),
  ];
  return (
    <svg className="contour-art" viewBox="0 0 1000 320" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {rings.map((d, i) => <path key={i} d={d} />)}
    </svg>
  );
}

function contourRings(cx: number, cy: number, count: number, seed: number) {
  return Array.from({ length: count }, (_, ring) => {
    const base = 26 + ring * 24;
    const points = Array.from({ length: 73 }, (_, step) => {
      const angle = (step / 72) * Math.PI * 2;
      const wobble = 1 + 0.12 * Math.sin(3 * angle + seed + ring * 0.35) + 0.06 * Math.sin(5 * angle - seed * 2);
      return `${(cx + Math.cos(angle) * base * wobble * 1.5).toFixed(1)},${(cy + Math.sin(angle) * base * wobble).toFixed(1)}`;
    });
    return `M${points.join('L')}Z`;
  });
}
