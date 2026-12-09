import { useEffect, useRef } from 'react';

/** Reloads a list when the tab becomes visible again, when the window gets focus, and when a new notification
 *  arrives (the bell fires 'linguify:new-notices'), so actions taken in another tab or by another person (a
 *  recruiter's decision, a learner's submitted task, a teacher's review) appear without reloading the page.
 *  Calls are at most one every 3 seconds. */
export default function useLiveRefresh(load, deps = []) {
  const last = useRef(0);
  const fn = useRef(load);
  fn.current = load;
  useEffect(() => {
    const run = () => {
      if (document.visibilityState === 'hidden') return;
      const now = Date.now();
      if (now - last.current < 3000) return;
      last.current = now;
      try { fn.current(); } catch { /* the caller handles its own errors */ }
    };
    document.addEventListener('visibilitychange', run);
    window.addEventListener('focus', run);
    window.addEventListener('linguify:new-notices', run);
    return () => {
      document.removeEventListener('visibilitychange', run);
      window.removeEventListener('focus', run);
      window.removeEventListener('linguify:new-notices', run);
    };
  }, deps);
}
