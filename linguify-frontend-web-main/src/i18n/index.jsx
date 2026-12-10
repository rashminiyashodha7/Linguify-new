import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import en from './en';
import si from './si';
import ta from './ta';
import adminEn from './admin.en';
import adminSi from './admin.si';
import adminTa from './admin.ta';
import coachEn from './coach.en';
import coachSi from './coach.si';
import coachTa from './coach.ta';
import purposeEn from './purpose.en';
import purposeSi from './purpose.si';
import purposeTa from './purpose.ta';
import reportEn from './report.en';
import reportSi from './report.si';
import reportTa from './report.ta';
import trustEn from './trust.en';
import trustSi from './trust.si';
import trustTa from './trust.ta';
import settingsEn from './settings.en';
import settingsSi from './settings.si';
import settingsTa from './settings.ta';
import uxEn from './ux.en';
import uxSi from './ux.si';
import uxTa from './ux.ta';
import classroomEn from './classroom.en';
import classroomSi from './classroom.si';
import classroomTa from './classroom.ta';
import siteEn from './site.en';
import siteSi from './site.si';
import siteTa from './site.ta';
import payEn from './pay.en';
import paySi from './pay.si';
import payTa from './pay.ta';

// Interface languages. The speaking test itself is always in English.
export const LANGUAGES = [
  { code: 'en', label: 'English', short: 'EN' },
  { code: 'si', label: 'සිංහල', short: 'සිං' },
  { code: 'ta', label: 'தமிழ்', short: 'தமி' },
];
// the admin console's text is kept in its own files and merged here
const EN = { ...en, ...adminEn, ...coachEn, ...purposeEn, ...reportEn, ...trustEn, ...settingsEn, ...uxEn, ...classroomEn, ...siteEn, ...payEn };
const DICTS = {
  en: EN,
  si: { ...si, ...adminSi, ...coachSi, ...purposeSi, ...reportSi, ...trustSi, ...settingsSi, ...uxSi, ...classroomSi, ...siteSi, ...paySi },
  ta: { ...ta, ...adminTa, ...coachTa, ...purposeTa, ...reportTa, ...trustTa, ...settingsTa, ...uxTa, ...classroomTa, ...siteTa, ...payTa },
};
const STORAGE_KEY = 'linguify.lang';

function initialLanguage() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved && DICTS[saved]) return saved;
  } catch { /* storage may be blocked */ }
  const browser = (navigator.language || 'en').slice(0, 2).toLowerCase();
  return DICTS[browser] ? browser : 'en';
}

const I18nContext = createContext({ lang: 'en', setLang: () => {}, t: (k) => k, englishOnly: false, setLocks: () => {} });

export function I18nProvider({ children }) {
  const [chosen, setLangState] = useState(initialLanguage);
  // while a speaking test is running the whole interface is English and the menu is hidden; the learner's own
  // choice is kept and comes back when the test ends (it is not overwritten)
  const [locks, setLocks] = useState(0);
  const englishOnly = locks > 0;
  const lang = englishOnly ? 'en' : chosen;

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((code) => {
    if (!DICTS[code]) return;
    setLangState(code);
    try { localStorage.setItem(STORAGE_KEY, code); } catch { /* ignore */ }
  }, []);

  // t('key', {var: value}): the chosen language, then English, then the key itself
  const t = useCallback((key, vars) => {
    let text = DICTS[lang][key] ?? EN[key] ?? key;
    if (vars) {
      Object.entries(vars).forEach(([k, v]) => { text = text.split(`{${k}}`).join(String(v)); });
    }
    return text;
  }, [lang]);

  const value = useMemo(() => ({ lang, setLang, t, englishOnly, setLocks }), [lang, setLang, t, englishOnly]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export const useI18n = () => useContext(I18nContext);

/** English-only interface while `active` (the speaking test): a test of spoken English is not taken in the
 *  learner's first language, so the language menu disappears and every label is English until it ends. */
export function useEnglishOnly(active) {
  const { setLocks } = useContext(I18nContext);
  useEffect(() => {
    if (!active) return undefined;
    setLocks((n) => n + 1);
    return () => setLocks((n) => Math.max(0, n - 1));
  }, [active, setLocks]);
}
