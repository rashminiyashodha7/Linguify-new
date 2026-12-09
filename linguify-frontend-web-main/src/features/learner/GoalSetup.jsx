import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Target, GraduationCap, Briefcase, School, Info, AlertCircle, Loader2 } from 'lucide-react';
import { getGoal, saveGoal } from '../../api/auth';
import { fetchDashboardData } from '../../api/learning';
import LevelPicker from './LevelPicker';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import AppShell, { PageHeader } from '../../components/AppShell';
import { BANNERS } from '../../assets/images';

// values sent to the server stay in English; labels are translated (same keys as registration)
export const GOALS = [['IELTS Exam', 'auth.goalIelts'], ['Working Purpose', 'auth.goalWork'],
  ['Interview Preparation', 'auth.goalInterview'], ['General Improvement', 'auth.goalGeneral'], ['For School', 'auth.goalSchool']];
// IELTS bands of each CEFR level (thesis Table 3.4)
export const BANDS = { A1: '0–2.5', A2: '3.0–3.5', B1: '4.0–5.0', B2: '5.5–6.5', C1: '7.0–8.0', C2: '8.5–9.0' };
const AUDIENCE_ICON = { secondary: School, tertiary: GraduationCap, workplace: Briefcase };
export const SKIP_KEY = 'linguify.goalLater';

export default function GoalSetup() {
  const { t } = useI18n();
  const { user, updateUser } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ goal: user?.goal || '', target_level: user?.target_level || '',
    target_date: user?.target_date || '', guardian_consent: !!user?.guardian_consent });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [currentLevel, setCurrentLevel] = useState(null);
  const isSchool = user?.role === 'School Student';
  const isIELTS = (user?.pathway || '').toUpperCase() === 'IELTS';
  const audience = user?.audience || (isSchool ? 'secondary' : user?.role === 'University Student' ? 'tertiary' : 'workplace');
  const AudIcon = AUDIENCE_ICON[audience] || GraduationCap;
  const needsConsent = isSchool && !user?.guardian_consent;
  const workGoal = ['Working Purpose', 'Interview Preparation'].includes(form.goal);
  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);

  useEffect(() => {
    getGoal().then((r) => {
      const u = r.data.user;
      updateUser(u);
      setForm((f) => ({ goal: u.goal || f.goal, target_level: u.target_level || '', target_date: u.target_date || '',
        guardian_consent: !!u.guardian_consent }));
    }).catch(() => {});
    // the learner's measured level (if any), so the picker can show "you are here" and a realistic next target
    fetchDashboardData().then((r) => setCurrentLevel(r.data?.current_level || r.data?.goal?.current_level || null)).catch(() => {});
  }, []);

  const save = async () => {
    setError('');
    if (!form.goal) { setError(t('goal.chooseGoal')); return; }
    if (needsConsent && !form.guardian_consent) { setError(t('goal.guardianNeeded')); return; }
    setBusy(true);
    try {
      const res = await saveGoal(form);
      updateUser(res.data.user);
      navigate('/dashboard', { replace: true });
    } catch (e) {
      setError(e.response?.data?.error || 'Could not save your goal.');
    } finally {
      setBusy(false);
    }
  };
  const later = () => {
    try { sessionStorage.setItem(SKIP_KEY, '1'); } catch { /* storage may be blocked */ }
    navigate('/dashboard', { replace: true });
  };

  return (
    <AppShell>
      <PageHeader title={t('goal.title')} subtitle={t('goal.subtitle')} image={BANNERS.goal} />
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="card card-pad">
          <div className="flex items-start gap-3">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><AudIcon size={22} /></span>
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{t('goal.youAre')}</div>
              <p className="mt-1 text-sm text-slate-700 leading-relaxed">{t(`goal.aud.${audience}`)}</p>
              <p className="mt-2 flex gap-1.5 text-xs text-slate-500"><Info size={14} className="shrink-0 mt-0.5" />{t('goal.scope')}</p>
            </div>
          </div>
        </div>

        <div className="card card-pad space-y-6">
          <fieldset>
            <legend className="mb-2 text-base font-semibold text-slate-900">{t('goal.whatFor')}</legend>
            <div className="grid sm:grid-cols-2 gap-2">
              {GOALS.map(([value, key]) => {
                const selected = form.goal === value;
                return (
                  <button key={value} type="button" aria-pressed={selected} onClick={() => setForm({ ...form, goal: value })}
                    className={`rounded-xl border p-3.5 text-left transition ${selected ? 'border-brand-600 bg-brand-50 ring-2 ring-brand-600/15' : 'border-slate-200 hover:border-slate-300'}`}>
                    <span className="block text-base font-semibold text-slate-900">{t(key)}</span>
                    <span className="mt-0.5 block text-sm text-slate-600">{t(`goal.gd.${value}`)}</span>
                  </button>
                );
              })}
            </div>
            {workGoal && <p className="mt-3 rounded-xl bg-brand-50 p-3 text-sm text-brand-800">{t(isSchool ? 'goal.workplaceSchool' : 'goal.workplaceSuggest')}</p>}
          </fieldset>

          <LevelPicker value={form.target_level} onChange={(v) => setForm({ ...form, target_level: v })} isIELTS={isIELTS}
            currentLevel={currentLevel} goal={form.goal} />

          <div className="max-w-sm">
            <label htmlFor="date" className="label">{t('goal.date')}</label>
            <input id="date" type="date" className="input" min={tomorrow} value={form.target_date || ''}
              onChange={(e) => setForm({ ...form, target_date: e.target.value })} />
            <p className="mt-1 text-xs text-slate-500">{t('goal.dateHint')}</p>
          </div>
          <p className="flex gap-1.5 text-sm text-slate-500"><Target size={15} className="shrink-0 mt-0.5" />{t(isIELTS ? 'goal.scaleIelts' : 'goal.scaleCefr')}</p>

          {needsConsent && (
            <label className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
              <input type="checkbox" className="mt-0.5 h-4 w-4" checked={form.guardian_consent}
                onChange={(e) => setForm({ ...form, guardian_consent: e.target.checked })} />
              {t('goal.guardian')}
            </label>
          )}

          {error && <p role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700"><AlertCircle size={17} className="shrink-0" />{error}</p>}

          <div className="flex gap-3">
            <button type="button" onClick={later} className="btn-secondary flex-1">{t('goal.skip')}</button>
            <button type="button" disabled={busy} onClick={save} className="btn-primary flex-[2]">
              {busy ? <Loader2 size={18} className="animate-spin" /> : null}{t('goal.save')}
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
