import React from 'react';
import { Sun, Moon } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';
import { useI18n } from '../../i18n';
import { useAuth } from '../../context/AuthContext';
import { savePreferences } from '../../api/engagement';

/** Light / dark switch in the top bar (the full choice, including "same as my device", is in Settings). */
export default function ThemeToggle() {
  const { resolved, setTheme } = useTheme();
  const { t } = useI18n();
  const { user, updateUser } = useAuth();
  const next = resolved === 'dark' ? 'light' : 'dark';
  const change = () => {
    setTheme(next);
    if (user) {
      updateUser({ ui_prefs: { ...(user.ui_prefs || {}), theme: next } });
      savePreferences({ theme: next }).catch(() => {});
    }
  };
  return (
    <button type="button" onClick={change} aria-label={t(`ux.switchTo.${next}`)} title={t(`ux.switchTo.${next}`)} data-guide="theme"
      className="grid h-10 w-10 place-items-center rounded-full text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
      {resolved === 'dark' ? <Sun size={19} /> : <Moon size={19} />}
    </button>
  );
}

