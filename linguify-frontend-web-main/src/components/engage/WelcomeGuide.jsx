import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Sparkles, Target, Mic, FileBarChart2, Share2, Bell, Users, ClipboardCheck, MessageSquare, Building2, ListChecks,
  ShieldCheck, ArrowRight, ArrowLeft, Sun, Moon, Monitor, Check, Headphones, LineChart,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useI18n, LANGUAGES } from '../../i18n';
import { useTheme } from '../../context/ThemeContext';
import { savePreferences } from '../../api/engagement';
import { roleKind } from '../../utils/roles';
import Photo from '../Photo';
import { IMAGES } from '../../assets/images';

// Steps by role: [icon, colour, key, link]. The text is in the i18n files (ux.g.<role>.<key>.t / .d).
const STEPS = {
  learner: [
    [Target, 'bg-violet-50 text-violet-600', 'goal', '/goal'],
    [Mic, 'bg-brand-50 text-brand-600', 'test', '/speaking-room'],
    [FileBarChart2, 'bg-emerald-50 text-emerald-600', 'report', null],
    [LineChart, 'bg-sky-50 text-sky-700', 'progress', '/dashboard'],
    [Share2, 'bg-amber-50 text-amber-700', 'share', null],
  ],
  teacher: [
    [Users, 'bg-brand-50 text-brand-600', 'classes', '/portal'],
    [ClipboardCheck, 'bg-emerald-50 text-emerald-600', 'review', '/portal'],
    [MessageSquare, 'bg-sky-50 text-sky-700', 'messages', '/portal'],
  ],
  recruiter: [
    [Building2, 'bg-amber-50 text-amber-700', 'org', '/settings/organisation'],
    [ListChecks, 'bg-brand-50 text-brand-600', 'requirement', '/portal'],
    [ShieldCheck, 'bg-emerald-50 text-emerald-600', 'verify', '/portal'],
  ],
  admin: [
    [ShieldCheck, 'bg-brand-50 text-brand-600', 'approve', '/admin?tab=users'],
    [ClipboardCheck, 'bg-emerald-50 text-emerald-600', 'quality', '/admin?tab=quality'],
  ],
};
const LOCAL = (id) => `linguify.guideDone.${id}`;

/** Opens the guide again (Settings > Appearance & help). */
export function restartGuide() {
  window.dispatchEvent(new Event('linguify:guide'));
}

/** A short guide on the first visit after registration: what Linguify does, the few steps that matter for this
 *  role, and the language and theme choice. Skippable at any time; can be reopened from Settings. */
export default function WelcomeGuide() {
  const { t, lang, setLang } = useI18n();
  const { theme, setTheme } = useTheme();
  const { user, updateUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const kind = roleKind(user?.role);
  const steps = STEPS[kind] || STEPS.learner;
  const [open, setOpen] = useState(false);
  const [i, setI] = useState(0);

  useEffect(() => {
    if (!user) return;
    let local = false;
    try { local = localStorage.getItem(LOCAL(user.id)) === '1'; } catch { /* ignore */ }
    // not over the speaking test, and a learner first sets their goal (the goal page then hands over to the guide)
    if (!user.ui_prefs?.guide_done && !local && !['/speaking-room', '/goal'].includes(location.pathname)) setOpen(true);
  }, [user?.id, location.pathname]);

  useEffect(() => {
    const reopen = () => { setI(0); setOpen(true); };
    window.addEventListener('linguify:guide', reopen);
    return () => window.removeEventListener('linguify:guide', reopen);
  }, []);

  const finish = (to) => {
    setOpen(false);
    try { localStorage.setItem(LOCAL(user.id), '1'); } catch { /* ignore */ }
    updateUser({ ui_prefs: { ...(user.ui_prefs || {}), guide_done: true } });
    savePreferences({ guide_done: true }).catch(() => {});
    if (typeof to === 'string') navigate(to);
  };

  useEffect(() => {
    if (!open) return undefined;
    const esc = (e) => e.key === 'Escape' && finish();
    document.addEventListener('keydown', esc);
    return () => document.removeEventListener('keydown', esc);
  }, [open]);

  if (!open || !user) return null;
  const total = steps.length + 2; // welcome, the role's steps, and "you're ready"
  const step = i > 0 && i <= steps.length ? steps[i - 1] : null;
  const first = (user.full_name || '').split(' ')[0];

  return (
    <div className="fixed inset-0 z-[60] grid place-items-center bg-slate-900/55 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="guide-title">
      <div className="card relative w-full max-w-lg overflow-hidden animate-fade-up">
        <div className="h-1.5 bg-slate-100"><div className="h-full bg-brand-gradient transition-all duration-300" style={{ width: `${((i + 1) / total) * 100}%` }} /></div>
        <div className="p-6 sm:p-8">
          <div className="mb-1 flex items-center justify-between text-xs font-medium text-slate-400">
            <span>{t('ux.gStep', { n: i + 1, total })}</span>
            {i < total - 1 && <button onClick={() => finish()} className="font-semibold text-slate-500 hover:text-slate-800">{t('ux.gSkip')}</button>}
          </div>

          {i === 0 && (
            <div>
              <div className="relative -mx-6 -mt-1 mb-2 sm:-mx-8">
                <Photo img={IMAGES.welcomeGuide} decorative eager className="h-36 w-full sm:h-40" />
                <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-white via-white/10 to-transparent dark:from-[#111a2e]" aria-hidden="true" />
                <span className="absolute -bottom-3 left-6 grid h-14 w-14 place-items-center rounded-xl bg-brand-gradient text-white shadow-lift ring-4 ring-white sm:left-8 dark:ring-[#111a2e]"><Sparkles size={28} /></span>
              </div>
              <h2 id="guide-title" className="mt-6 text-2xl font-bold text-slate-900">{first ? t('ux.gHiName', { name: first }) : t('ux.gHi')}</h2>
              <p className="mt-2 text-[15px] leading-relaxed text-slate-600">{t(`ux.g.${kind}.intro`)}</p>
              <div className="mt-6 space-y-4">
                <div>
                  <div className="label">{t('ux.gLanguage')}</div>
                  <div className="flex flex-wrap gap-1.5">
                    {LANGUAGES.map((l) => (
                      <button key={l.code} type="button" onClick={() => setLang(l.code)} aria-pressed={lang === l.code}
                        className={`rounded-lg border px-3 py-1.5 text-sm font-medium transition ${lang === l.code ? 'border-brand-600 bg-brand-50 text-brand-700' : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>{l.label}</button>
                    ))}
                  </div>
                </div>
                <div>
                  <div className="label">{t('ux.theme')}</div>
                  <div className="flex flex-wrap gap-1.5">
                    {[['light', Sun], ['dark', Moon], ['system', Monitor]].map(([id, Icon]) => (
                      <button key={id} type="button" onClick={() => setTheme(id)} aria-pressed={theme === id} title={t(`ux.theme.${id}`)}
                        className={`flex items-center gap-1.5 whitespace-nowrap rounded-lg border px-3 py-1.5 text-sm font-medium transition ${theme === id ? 'border-brand-600 bg-brand-50 text-brand-700' : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>
                        <Icon size={15} />{t(`ux.theme.${id}`)}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {step && (() => {
            const [Icon, tone, key, link] = step;
            return (
              <div>
                <span className={`mt-3 grid h-14 w-14 place-items-center rounded-xl ${tone}`}><Icon size={28} /></span>
                <h2 id="guide-title" className="mt-5 text-2xl font-bold text-slate-900">{t(`ux.g.${kind}.${key}.t`)}</h2>
                <p className="mt-2 text-[15px] leading-relaxed text-slate-600">{t(`ux.g.${kind}.${key}.d`)}</p>
                {key === 'test' && (
                  <ul className="mt-4 space-y-2 rounded-xl bg-slate-50 p-4 text-sm text-slate-700">
                    {['tip1', 'tip2', 'tip3'].map((k) => <li key={k} className="flex gap-2"><Headphones size={16} className="mt-0.5 shrink-0 text-brand-600" />{t(`ux.g.learner.test.${k}`)}</li>)}
                  </ul>
                )}
                {link && link !== location.pathname && (
                  <button onClick={() => finish(link)} className="mt-4 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-600 hover:underline">
                    {t('ux.gGoThere')}<ArrowRight size={15} />
                  </button>
                )}
              </div>
            );
          })()}

          {i === total - 1 && (
            <div>
              <span className="mt-3 grid h-14 w-14 place-items-center rounded-xl bg-emerald-50 text-emerald-600"><Check size={30} /></span>
              <h2 id="guide-title" className="mt-5 text-2xl font-bold text-slate-900">{t('ux.gReady')}</h2>
              <p className="mt-2 text-[15px] leading-relaxed text-slate-600">{t('ux.gReadyText')}</p>
              <p className="mt-4 flex gap-2 rounded-xl bg-slate-50 p-3 text-sm text-slate-600"><Bell size={17} className="mt-0.5 shrink-0 text-brand-600" />{t('ux.gBellTip')}</p>
            </div>
          )}

          <div className="mt-8 flex items-center justify-between gap-3">
            <div className="flex gap-1.5" aria-hidden="true">
              {Array.from({ length: total }).map((_, n) => <span key={n} className={`h-2 rounded-full transition-all ${n === i ? 'w-6 bg-brand-600' : 'w-2 bg-slate-200'}`} />)}
            </div>
            <div className="flex gap-2">
              {i > 0 && <button onClick={() => setI(i - 1)} className="btn-secondary"><ArrowLeft size={16} />{t('ux.gBack')}</button>}
              {i < total - 1
                ? <button onClick={() => setI(i + 1)} className="btn-primary">{t(i === 0 ? 'ux.gStart' : 'ux.gNext')}<ArrowRight size={16} /></button>
                : <button onClick={() => finish(kind === 'learner' ? '/speaking-room' : undefined)} className="btn-primary">{t(kind === 'learner' ? 'ux.gFirstTest' : 'ux.gDone')}<ArrowRight size={16} /></button>}
            </div>
          </div>
          {i === total - 1 && kind === 'learner' && <button onClick={() => finish()} className="mt-3 w-full text-center text-sm text-slate-500 hover:text-slate-800">{t('ux.gLater')}</button>}
        </div>
      </div>
    </div>
  );
}
