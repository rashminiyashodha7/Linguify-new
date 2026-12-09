import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

// Light, dark or "system" (follows the device). Saved on this device at once (index.html applies it before the
// first paint) and, when signed in, on the account so it follows the user to other devices.
export const THEMES = ['light', 'dark', 'system'];
const KEY = 'linguify.theme';
// text size of the whole interface (rem-based, so every page scales): normal, large, larger
export const TEXT_SIZES = { normal: '100%', large: '112.5%', larger: '125%' };
const SIZE_KEY = 'linguify.textSize';
const media = () => (typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null);

function saved() {
  try { const t = localStorage.getItem(KEY); return THEMES.includes(t) ? t : 'system'; } catch { return 'system'; }
}

function savedSize() {
  try { const v = localStorage.getItem(SIZE_KEY); return TEXT_SIZES[v] ? v : 'normal'; } catch { return 'normal'; }
}

const ThemeContext = createContext({ theme: 'system', resolved: 'light', setTheme: () => {}, textSize: 'normal', setTextSize: () => {} });

export function ThemeProvider({ children }) {
  const [theme, setThemeState] = useState(saved);
  const [systemDark, setSystemDark] = useState(() => !!media()?.matches);
  const [textSize, setTextSizeState] = useState(savedSize);

  useEffect(() => { document.documentElement.style.fontSize = TEXT_SIZES[textSize]; }, [textSize]);
  const setTextSize = useCallback((v) => {
    if (!TEXT_SIZES[v]) return;
    setTextSizeState(v);
    try { localStorage.setItem(SIZE_KEY, v); } catch { /* ignore */ }
  }, []);

  useEffect(() => {
    const m = media();
    if (!m) return undefined;
    const on = (e) => setSystemDark(e.matches);
    m.addEventListener ? m.addEventListener('change', on) : m.addListener(on);
    return () => (m.removeEventListener ? m.removeEventListener('change', on) : m.removeListener(on));
  }, []);

  const resolved = theme === 'system' ? (systemDark ? 'dark' : 'light') : theme;
  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', resolved === 'dark');
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', resolved === 'dark' ? '#0b1120' : '#4338ca');
  }, [resolved]);

  const setTheme = useCallback((t) => {
    if (!THEMES.includes(t)) return;
    setThemeState(t);
    try { localStorage.setItem(KEY, t); } catch { /* ignore */ }
  }, []);

  const value = useMemo(() => ({ theme, resolved, setTheme, textSize, setTextSize }),
    [theme, resolved, setTheme, textSize, setTextSize]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
