// Filters and selections live in the URL, so a view can be bookmarked or shared
// and the back button undoes the last change.
import { useCallback, useSyncExternalStore } from 'react';

function subscribe(callback: () => void) {
  window.addEventListener('popstate', callback);
  return () => window.removeEventListener('popstate', callback);
}

export function useUrlState() {
  const search = useSyncExternalStore(subscribe, () => window.location.search);
  const params = new URLSearchParams(search);

  const update = useCallback((changes: Record<string, string | undefined>, push = true) => {
    const next = new URLSearchParams(window.location.search);
    for (const [key, value] of Object.entries(changes)) {
      if (value === undefined || value === '') next.delete(key);
      else next.set(key, value);
    }
    const query = next.toString();
    const url = `${window.location.pathname}${query ? `?${query}` : ''}`;
    window.history[push ? 'pushState' : 'replaceState'](null, '', url);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }, []);

  return { get: (key: string) => params.get(key) ?? undefined, update };
}
