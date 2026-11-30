import { useEffect, useRef, useState } from 'react';

const reducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/**
 * Animate a number from its previous value to `target`, for headline figures.
 * Example: switching from 4 weeks to 26 weeks counts 14 h up to 197 h in
 * about 0.8 s. People who ask their system for reduced motion get the final
 * value at once.
 */
export function useCountUp(target: number, durationMs = 800) {
  const [value, setValue] = useState(target);
  const from = useRef(target);

  useEffect(() => {
    if (reducedMotion()) {
      setValue(target);
      from.current = target;
      return;
    }
    const start = performance.now();
    const origin = from.current;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - (1 - t) ** 3; // fast start, gentle stop
      setValue(origin + (target - origin) * eased);
      if (t < 1) frame = requestAnimationFrame(tick);
      else from.current = target;
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target, durationMs]);

  return value;
}
