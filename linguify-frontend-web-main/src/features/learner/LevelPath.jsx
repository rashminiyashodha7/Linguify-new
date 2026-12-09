import React, { useEffect, useState } from 'react';
import { Route, TrendingDown, TrendingUp, Minus, ArrowRight, AlertTriangle, Flag } from 'lucide-react';
import { fetchLevelPath } from '../../api/learning';
import { useI18n } from '../../i18n';
import { CardTitle } from './LearnerInsights';

const TREND = {
  placed: ['badge-brand', Flag], rising: ['badge-green', TrendingUp], recovering: ['badge-green', TrendingUp],
  stable: ['badge-gray', Minus], dropping: ['badge-amber', TrendingDown], new: ['badge-gray', Flag],
};
const MEASURE_BETTER_LOW = ['pauses_per_minute', 'mean_pause_s', 'fillers_per_minute'];

function ChangeRow({ d, t }) {
  const label = d.kind === 'criterion' ? t(`crit.${d.name}`) : t(`level.measure.${d.name}`);
  return (
    <li className="flex items-center justify-between gap-3 rounded-lg bg-white/70 px-3 py-1.5 text-sm">
      <span>{label}</span>
      <span className="font-semibold tabular-nums">{d.before} <ArrowRight size={12} className="inline" /> {d.latest}
        {d.kind === 'metric' && MEASURE_BETTER_LOW.includes(d.name) && <span className="ml-1 text-[10px] font-normal opacity-70">({t('level.lowerBetter')})</span>}
      </span>
    </li>
  );
}

/** Placement, working level, trend, what changed since earlier sessions, and what the next assessment targets.
 *  Every value comes from the level policy (learning service), so the learner sees the reasons, not a guess. */
export default function LevelPath({ track }) {
  const { t } = useI18n();
  const [s, setS] = useState(null);
  useEffect(() => { fetchLevelPath(track).then((r) => setS(r.data)).catch(() => setS(null)); }, [track]);
  if (!s) return null;

  if (s.status === 'placement') {
    return (
      <div className="card card-pad">
        <CardTitle icon={Route} color="text-brand-600">{t('level.title')}</CardTitle>
        <p className="text-sm text-slate-600 leading-relaxed">{t('level.placementIntro')}</p>
        <div className="mt-3 flex flex-wrap gap-1.5">{(s.next?.staircase || []).map((l) => <span key={l} className="badge-brand">{l}</span>)}</div>
      </div>
    );
  }

  const [trendCls, TrendIcon] = TREND[s.trend] || TREND.stable;
  const declined = s.comparison?.declined || [];
  const improved = s.comparison?.improved || [];
  const showDrop = s.drop?.detected || s.drop?.below_peak;
  const targets = s.next?.targets || {};
  return (
    <div className="card card-pad">
      <CardTitle icon={Route} color="text-brand-600" right={<span className={`${trendCls} inline-flex items-center gap-1`}><TrendIcon size={13} />{t(`level.trend.${s.trend}`)}</span>}>
        {t('level.title')}
      </CardTitle>

      <div className="grid gap-x-8 gap-y-4 lg:grid-cols-2">
      <div className="min-w-0">
      <div className="grid grid-cols-3 gap-2 text-center">
        <div className="rounded-lg border border-slate-200 p-3"><div className="text-[11px] font-medium text-slate-500">{t('level.placement')}</div><div className="mt-1 text-xl font-bold text-slate-800">{s.placement?.level}</div></div>
        <div className="rounded-lg border-2 border-brand-600 p-3"><div className="text-[11px] font-medium text-brand-700">{t('level.working')}</div><div className="mt-1 text-xl font-bold text-slate-900">{s.working_level}</div></div>
        <div className="rounded-lg border border-slate-200 p-3"><div className="text-[11px] font-medium text-slate-500">{t('level.best')}</div><div className="mt-1 text-xl font-bold text-slate-800">{s.peak_level}</div></div>
      </div>

      {s.history?.length > 1 && (
        <div className="mt-4">
          <div className="text-xs font-semibold text-slate-500">{t('level.path')}</div>
          <div className="mt-1.5 flex flex-wrap items-center gap-1">
            {s.history.map((h, i) => {
              const up = h.working_level_before && h.working_level_after > h.working_level_before;
              const down = h.working_level_before && h.working_level_after < h.working_level_before;
              return (
                <React.Fragment key={i}>
                  {i > 0 && <span className={`text-xs ${up ? 'text-emerald-500' : down ? 'text-red-500' : 'text-slate-300'}`}>{up ? '▲' : down ? '▼' : '·'}</span>}
                  <span title={`${h.date}: ${h.score} (${h.level}) — ${h.decision}`}
                    className={`rounded-md px-1.5 py-0.5 text-xs font-bold ${h.drop ? 'bg-red-50 text-red-700 ring-1 ring-red-200' : 'bg-slate-100 text-slate-700'}`}>{h.working_level_after}</span>
                </React.Fragment>
              );
            })}
          </div>
        </div>
      )}

      {showDrop && (
        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-900">
          <p className="flex gap-2 text-sm font-semibold"><AlertTriangle size={16} className="shrink-0 mt-0.5" />
            {s.drop?.detected ? t('level.dropTitle', { change: Math.abs(s.change ?? 0) }) : t('level.belowPeak', { peak: s.peak_level })}
          </p>
          {declined.length > 0 && (
            <>
              <p className="mt-2 text-xs">{t('level.whatChanged', { n: s.comparison.against_sessions })}</p>
              <ul className="mt-1.5 space-y-1">{declined.map((d) => <ChangeRow key={d.name} d={d} t={t} />)}</ul>
            </>
          )}
          <p className="mt-2 text-xs leading-relaxed">{t('level.recoverPlan', { level: s.working_level, peak: s.peak_level })}</p>
          {s.drop?.large && <p className="mt-1 text-xs">{t('level.largeDrop')}</p>}
        </div>
      )}

      {!showDrop && improved.length > 0 && (
        <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">
          <p className="text-sm font-semibold">{t('level.improved')}</p>
          <ul className="mt-1.5 space-y-1">{improved.map((d) => <ChangeRow key={d.name} d={d} t={t} />)}</ul>
        </div>
      )}

      </div>
      <div className="min-w-0">
      <div className="rounded-lg border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-sm font-semibold text-slate-800">{t('level.next')}</span>
          <span className="badge-brand">{t(`level.mode.${s.next?.mode}`)}</span>
        </div>
        <div className="mt-2 grid grid-cols-3 gap-2 text-center text-xs">
          {['part_1', 'part_2', 'part_3'].map((p, i) => (
            <div key={p} className="rounded-md bg-slate-50 p-2 ring-1 ring-slate-200">
              <div className="text-slate-500">{t('dash.part', { n: i + 1 })}</div>
              <div className="font-bold text-slate-800">{targets[p]}</div>
            </div>
          ))}
        </div>
        <p className="mt-2 text-xs text-slate-500">{t(`level.modeText.${s.next?.mode}`, { level: s.working_level })}</p>
        {s.focus?.criteria?.length > 0 && (
          <p className="mt-1 text-xs text-slate-500">{t('level.focus')}: {s.focus.criteria.map((c) => t(`crit.${c}`)).join(', ')}{s.focus.measures?.length ? `, ${s.focus.measures.map((m) => t(`level.measure.${m}`)).join(', ')}` : ''}</p>
        )}
      </div>
      <p className="mt-3 text-[11px] text-slate-400">{t('level.method', { change: s.thresholds?.change, window: s.thresholds?.window })} · {s.policy_version}</p>
      </div>
      </div>
    </div>
  );
}
