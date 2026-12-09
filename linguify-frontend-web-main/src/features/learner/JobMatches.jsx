import React, { useEffect, useMemo, useState } from 'react';
import { Briefcase, Target, Check, ArrowUpRight, Info, ChevronDown, Circle } from 'lucide-react';
import { fetchJobFields, fetchJobRecommendations } from '../../api/portal';
import { updateProfile } from '../../api/auth';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import { CardTitle } from './LearnerInsights';

// Thesis FR13 / 3.6.4.3, revised: English-intensive professional roles in Sri Lanka (data/jobs), four seniority
// tiers each, and a trained fit model on the learner's CURRENT measured English (portal job_fit.py; evidence in
// ml/job_matching). Recomputed on every visit, so the suggestions move when the level changes.
//
// Layout: one row per role. The role (title, category, how English is used) sits on the left; its four seniority
// levels sit side by side in equal columns on the right, so titles never wrap letter by letter. On narrow screens
// the levels form a 2 x 2 grid under the role.
const STATUS = {
  ready: { dot: 'text-emerald-600', ring: 'border-emerald-300 bg-emerald-50/60 dark:bg-emerald-500/10' },
  above: { dot: 'text-sky-600', ring: 'border-slate-200 bg-white dark:bg-transparent' },
  close: { dot: 'text-amber-600', ring: 'border-slate-200 bg-white dark:bg-transparent' },
  goal: { dot: 'text-slate-400', ring: 'border-slate-200 bg-slate-50/60 dark:bg-white/5' },
};
const SHOWN = 6;

function TierCell({ card, tier, onPick, chosen }) {
  const { t } = useI18n();
  const best = card.best === tier.tier;
  const next = card.next === tier.tier;
  const mine = chosen && chosen.role === card.id && chosen.tier === tier.tier;
  const st = STATUS[tier.status] || STATUS.goal;
  return (
    <button type="button" onClick={() => onPick(card, tier)} title={t('jobs2.setGoalHelp')} aria-pressed={mine}
      className={`flex h-full w-full flex-col rounded-lg border px-3 py-2.5 text-left transition-colors hover:border-slate-400
        ${best ? STATUS.ready.ring : st.ring} ${mine ? '!border-brand-600 ring-2 ring-brand-600/20' : ''}`}>
      <span className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{t(`jobs2.tier.${tier.tier}`)}</span>
        <span className="rounded border border-slate-200 bg-white px-1.5 text-[11px] font-bold text-slate-700 dark:bg-transparent">{tier.level}</span>
      </span>
      <span className="mt-1 text-sm font-semibold leading-snug text-slate-900">{tier.title}</span>
      <span className={`mt-auto flex items-center gap-1 pt-1.5 text-xs font-medium ${best ? 'text-emerald-700' : 'text-slate-500'}`}>
        {best ? <><Check size={13} />{t('jobs2.bestNow')}</>
          : next ? <><ArrowUpRight size={13} className="text-amber-600" />{t('jobs2.nextStep')}</>
            : <><Circle size={8} className={`fill-current ${st.dot}`} />{t(`jobs2.st.${tier.status}`)}</>}
        {mine && <span className="ml-auto inline-flex items-center gap-0.5 text-brand-700"><Target size={12} />{t('jobs2.yourGoalShort')}</span>}
      </span>
    </button>
  );
}

function RoleRow({ card, onPick, chosen, showCategory }) {
  return (
    <li className="grid gap-3 py-4 lg:grid-cols-[minmax(14rem,18rem)_1fr] lg:gap-5">
      <div className="min-w-0">
        <div className="font-semibold text-slate-900">{card.title}</div>
        {showCategory && <div className="text-xs font-medium text-slate-500">{card.category_name}</div>}
        <p className="mt-1 text-[13px] leading-snug text-slate-500">{card.english_use}</p>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {card.tiers.map((tier) => <TierCell key={tier.tier} card={card} tier={tier} onPick={onPick} chosen={chosen} />)}
      </div>
    </li>
  );
}

function TargetPanel({ target, onClear }) {
  const { t } = useI18n();
  const tier = target?.tier;
  if (!tier) return null;
  const below = [...tier.criteria.filter((c) => c.status === 'below').map((c) => t(`crit.${c.criterion}`)),
    ...tier.scales.filter((s) => s.status === 'below').map((s) => t(`jobs2.scale.${s.scale}`))];
  const unknown = tier.scales.filter((s) => s.status === 'not_assessed').map((s) => t(`jobs2.scale.${s.scale}`));
  const ok = tier.status === 'ready' || tier.status === 'above';
  return (
    <div className="mb-5 grid gap-4 rounded-lg border border-slate-200 bg-slate-50/70 p-4 sm:grid-cols-[1fr_auto] dark:bg-white/5">
      <div className="min-w-0">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500"><Target size={13} />{t('jobs2.yourGoal')}</p>
        <p className="mt-1 text-base font-semibold text-slate-900">{tier.title} <span className="ml-1 badge-gray">CEFR {tier.level}</span></p>
        <p className="text-xs text-slate-500">{target.role.title} · {target.role.category_name}</p>
        <p className={`mt-2 text-sm font-medium ${ok ? 'text-emerald-700' : 'text-slate-800'}`}>{t(`jobs2.goal.${tier.status}`, { level: tier.level })}</p>
        {below.length > 0 && <p className="mt-1 text-sm text-slate-600">{t('jobs2.workOn', { list: below.join(', ') })}</p>}
        {unknown.length > 0 && <p className="mt-1 text-xs text-slate-500">{t('jobs2.notMeasured', { list: unknown.join(', ') })}</p>}
      </div>
      <div><button type="button" onClick={onClear} className="btn-secondary btn-sm">{t('jobs2.clearGoal')}</button></div>
    </div>
  );
}

export default function JobMatches() {
  const { t } = useI18n();
  const { user, updateUser } = useAuth();
  const [fields, setFields] = useState([]);
  const [field, setField] = useState(user?.job_field || '');
  const [goal, setGoal] = useState(user?.career_role ? { role: user.career_role, tier: user.career_tier || 'associate' } : null);
  const [data, setData] = useState(null);
  const [all, setAll] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    fetchJobFields().then((r) => setFields(r.data.fields || [])).catch(() => setError(true));
  }, []);
  // a saved field from the old O*NET list is not a catalogue category: treat it as "all"
  const validField = fields.some((f) => f.field === field) ? field : '';

  useEffect(() => {
    setData(null);
    fetchJobRecommendations(validField, goal?.role, goal?.tier).then((r) => setData(r.data)).catch(() => setError(true));
  }, [validField, goal?.role, goal?.tier]);

  const save = (patch) => updateProfile(patch).then(() => updateUser(patch)).catch(() => {});
  const choose = (value) => { setField(value); setAll(false); save({ job_field: value || null }); };
  const pick = (card, tier) => {
    const g = { role: card.id, tier: tier.tier };
    setGoal(g);
    save({ career_role: g.role, career_tier: g.tier });
  };
  const clear = () => { setGoal(null); save({ career_role: null, career_tier: null }); };

  const cards = useMemo(() => (data?.cards || []), [data]);
  if (error) return null;
  return (
    <section className="card card-pad" aria-labelledby="jobs-title">
      <CardTitle icon={Briefcase} subtitle={data?.level ? t('jobs2.summary', { level: data.level, n: data.ready_total, total: data.field_total }) : null}
        right={(
          <div className="w-full sm:w-72">
            <label className="sr-only" htmlFor="job-field">{t('jobs2.category')}</label>
            <select id="job-field" className="input !py-2" value={validField} onChange={(e) => choose(e.target.value)}>
              <option value="">{t('jobs2.allCategories')}</option>
              {fields.map((f) => <option key={f.field} value={f.field}>{f.name} ({f.roles})</option>)}
            </select>
          </div>
        )}>
        <span id="jobs-title">{t('jobs2.title')}</span>
      </CardTitle>

      {!data ? <div className="h-40 animate-pulse rounded-lg bg-slate-100" /> : !data.level ? (
        <p className="text-[15px] text-slate-600">{t('jobs.needAssessment')}</p>
      ) : (
        <>
          <TargetPanel target={data.target} onClear={clear} />
          {data.basis === 'workplace' && <p className="mb-2 text-sm text-slate-600">{t('jobs.basisWorkplace')}</p>}
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-slate-200 pb-3 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5"><Check size={13} className="text-emerald-600" />{t('jobs2.bestNow')}</span>
            <span className="inline-flex items-center gap-1.5"><ArrowUpRight size={13} className="text-amber-600" />{t('jobs2.nextStep')}</span>
            <span className="inline-flex items-center gap-1.5"><Circle size={8} className="fill-current text-sky-600" />{t('jobs2.st.above')}</span>
            <span className="inline-flex items-center gap-1.5"><Circle size={8} className="fill-current text-slate-400" />{t('jobs2.st.goal')}</span>
            {!goal && <span className="inline-flex items-center gap-1.5 sm:ml-auto"><Target size={13} />{t('jobs2.pickHint')}</span>}
          </div>
          <ul className="divide-y divide-slate-200 dark:divide-[#24304b]">
            {(all ? cards : cards.slice(0, SHOWN)).map((c) => (
              <RoleRow key={c.id} card={c} onPick={pick} chosen={goal} showCategory={!validField} />
            ))}
          </ul>
          {cards.length > SHOWN && (
            <button type="button" onClick={() => setAll(!all)} className="btn-secondary btn-sm mt-2">
              {all ? t('jobs2.showFewer') : t('jobs2.showAll', { n: cards.length })}<ChevronDown size={15} className={all ? 'rotate-180' : ''} />
            </button>
          )}
          <p className="mt-4 flex gap-1.5 border-t border-slate-200 pt-3 text-xs leading-relaxed text-slate-500"><Info size={13} className="mt-0.5 shrink-0" />{t('jobs2.note')}</p>
        </>
      )}
    </section>
  );
}
