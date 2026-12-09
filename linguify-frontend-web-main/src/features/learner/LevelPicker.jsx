import React, { useMemo, useState } from 'react';
import { HelpCircle, Sparkles, Check, X, ArrowRight } from 'lucide-react';
import { useI18n } from '../../i18n';

export const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const TONE = {
  A1: 'from-sky-400 to-sky-500', A2: 'from-sky-500 to-teal-500', B1: 'from-teal-500 to-emerald-500',
  B2: 'from-emerald-500 to-brand-500', C1: 'from-brand-500 to-accent-500', C2: 'from-accent-500 to-accent-700',
};
// IELTS bands of each CEFR level (thesis Table 3.4)
const BANDS = { A1: '0–2.5', A2: '3.0–3.5', B1: '4.0–5.0', B2: '5.5–6.5', C1: '7.0–8.0', C2: '8.5–9.0' };
// the level commonly asked for each goal, used when the learner has no assessed level yet
const GOAL_HINT = { 'IELTS Exam': 'B2', 'Working Purpose': 'B2', 'Interview Preparation': 'B2', 'General Improvement': 'B1', 'For School': 'B1' };

export const nextLevel = (lvl) => LEVELS[Math.min(LEVELS.indexOf(lvl) + 1, LEVELS.length - 1)];

/** The six CEFR levels from the lowest to the highest, in plain words, so a learner can see where each one sits. */
export function LevelLadder({ current, compact = false }) {
  const { t } = useI18n();
  return (
    <div>
      <div className="flex items-end gap-1" aria-hidden="true">
        {LEVELS.map((l, i) => (
          <div key={l} className="flex-1 text-center">
            <div className={`mx-auto w-full rounded-t-lg bg-gradient-to-t ${TONE[l]} ${current === l ? 'ring-2 ring-offset-2 ring-brand-600' : 'opacity-80'}`}
              style={{ height: `${(compact ? 10 : 14) + i * (compact ? 5 : 8)}px` }} />
            <div className={`mt-1 text-sm font-bold ${current === l ? 'text-brand-700' : 'text-slate-700'}`}>{l}</div>
          </div>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs font-medium text-slate-500">
        <span>← {t('ux.lv.start')}</span><span>{t('ux.lv.top')} →</span>
      </div>
    </div>
  );
}

/** A short "Can you...?" self-check: the learner ticks what they can already do, and the picker suggests the next
 *  level up as a realistic target. This is a guide only: the first assessment measures the real level. */
function SelfCheck({ onSuggest, onClose }) {
  const { t } = useI18n();
  const [can, setCan] = useState({});
  const estimate = useMemo(() => {
    let level = null;
    for (const l of LEVELS) { if (can[l]) level = l; else break; }
    return level;
  }, [can]);
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-bold text-slate-900">{t('ux.lv.checkTitle')}</h3>
          <p className="mt-0.5 text-sm text-slate-600">{t('ux.lv.checkText')}</p>
        </div>
        <button type="button" onClick={onClose} className="btn-ghost !p-2" aria-label={t('common.close')}><X size={18} /></button>
      </div>
      <ul className="mt-4 space-y-2">
        {LEVELS.map((l) => (
          <li key={l}>
            <label className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition ${can[l] ? 'border-brand-600 bg-white' : 'border-slate-200 bg-white hover:border-slate-300'}`}>
              <input type="checkbox" className="mt-1 h-5 w-5 shrink-0 accent-brand-600" checked={!!can[l]} onChange={(e) => setCan({ ...can, [l]: e.target.checked })} />
              <span className="text-[15px] leading-snug text-slate-800">{t(`ux.lv.${l}.can`)}</span>
            </label>
          </li>
        ))}
      </ul>
      <div className="mt-4 rounded-xl bg-white p-4">
        {estimate ? (
          <>
            <p className="text-[15px] text-slate-700">{t('ux.lv.youAreAbout', { level: estimate, name: t(`ux.lv.${estimate}.name`) })}</p>
            <p className="mt-1 text-[15px] font-semibold text-slate-900">{estimate === 'C2' ? t('ux.lv.atTop') : t('ux.lv.suggest', { level: nextLevel(estimate), name: t(`ux.lv.${nextLevel(estimate)}.name`) })}</p>
            <button type="button" onClick={() => onSuggest(estimate === 'C2' ? 'C2' : nextLevel(estimate), estimate)} className="btn-primary mt-3">
              {t('ux.lv.useSuggestion')}<ArrowRight size={16} />
            </button>
          </>
        ) : <p className="text-[15px] text-slate-600">{t('ux.lv.tickFirst')}</p>}
        <p className="mt-3 text-xs text-slate-500">{t('ux.lv.guideOnly')}</p>
      </div>
    </div>
  );
}

/** Target-level choice for the goal page: large, readable level cards with what each level means in everyday
 *  words (and the IELTS band for IELTS learners), the learner's current level when known, a suggested target and
 *  a self-check for learners who do not know which level suits them. */
export default function LevelPicker({ value, onChange, isIELTS, currentLevel, goal }) {
  const { t } = useI18n();
  const [helping, setHelping] = useState(false);
  const [selfLevel, setSelfLevel] = useState(null);
  const now = currentLevel || selfLevel;
  const suggested = now ? (now === 'C2' ? 'C2' : nextLevel(now)) : GOAL_HINT[goal] || null;
  const choices = LEVELS.filter((l) => l !== 'A1'); // A1 is the starting level, not a target

  return (
    <fieldset className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <legend className="text-base font-semibold text-slate-900">{t('goal.target')}</legend>
          <p className="mt-0.5 text-sm text-slate-500">{t('ux.lv.pickText')}</p>
        </div>
        {!helping && (
          <button type="button" onClick={() => setHelping(true)} className="btn-secondary">
            <HelpCircle size={17} />{t('ux.lv.help')}
          </button>
        )}
      </div>

      <div className="rounded-xl bg-slate-50 p-4">
        <LevelLadder current={now} />
        <p className="mt-3 text-sm text-slate-600">{t('ux.lv.ladderText')}</p>
        {currentLevel && <p className="mt-1 text-sm font-semibold text-brand-700">{t('ux.lv.measured', { level: currentLevel })}</p>}
      </div>

      {helping && <SelfCheck onClose={() => setHelping(false)} onSuggest={(target, est) => { setSelfLevel(est); onChange(target); setHelping(false); }} />}

      <div role="radiogroup" aria-label={t('goal.target')} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {choices.map((l) => {
          const selected = value === l;
          const below = now && LEVELS.indexOf(l) <= LEVELS.indexOf(now) && l !== 'C2';
          return (
            <button key={l} type="button" role="radio" aria-checked={selected} onClick={() => onChange(l)}
              className={`relative rounded-xl border p-4 text-left transition ${selected ? 'border-brand-600 bg-brand-50 ring-2 ring-brand-600/20' : 'border-slate-200 bg-white hover:border-slate-300'} ${below && !selected && now !== l ? 'opacity-70' : ''}`}>
              <div className="flex items-center gap-3">
                <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-gradient-to-br ${TONE[l]} text-xl font-bold text-white shadow-sm`}>{l}</span>
                <div className="min-w-0">
                  <div className="text-base font-bold text-slate-900">{t(`ux.lv.${l}.name`)}</div>
                  {isIELTS && <div className="text-sm font-medium text-slate-600">{t('ux.lv.band', { band: BANDS[l] })}</div>}
                </div>
                {selected && <Check size={20} className="ml-auto shrink-0 text-brand-600" />}
              </div>
              <p className="mt-3 text-[15px] leading-snug text-slate-700">{t(`ux.lv.${l}.d`)}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {suggested === l && <span className="badge-green !text-xs"><Sparkles size={12} />{t(now ? 'ux.lv.recommended' : 'ux.lv.commonFor')}</span>}
                {now === l && <span className="badge-brand !text-xs">{t('ux.lv.youNow')}</span>}
                {below && now !== l && <span className="badge-gray !text-xs">{t('ux.lv.alreadyThere')}</span>}
              </div>
            </button>
          );
        })}
      </div>
      <button type="button" role="radio" aria-checked={!value} onClick={() => onChange('')}
        className={`w-full rounded-xl border px-4 py-3 text-left text-[15px] font-medium transition ${!value ? 'border-brand-600 bg-brand-50 text-brand-800' : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>
        {t('goal.targetNone')} <span className="font-normal text-slate-500">· {t('ux.lv.noneText')}</span>
      </button>
    </fieldset>
  );
}
