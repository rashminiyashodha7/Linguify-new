import React from 'react';
import { AlertTriangle, UserCheck, Activity, Sparkles, Server, Settings } from 'lucide-react';
import { Stat, Panel, Empty, useFormat } from './ui';

export function QualityTab({ data, onOpenTab }) {
  const { t, flag } = useFormat();
  const l = data.learning || {}, q = data.questions || {};
  const gates = Object.entries(q.gate_failures || {});
  return (
    <div className="space-y-6">
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={AlertTriangle} label={t('admin.waitingReview')} value={l.pending_review} hint={t('site.reviewByTeachers')} tone="amber" />
        <Stat icon={UserCheck} label={t('admin.teacherReviewed')} value={l.teacher_reviewed} tone="green" />
        <Stat icon={Activity} label={t('admin.meanSpread')} value={l.mean_run_spread} hint={t('admin.meanSpreadHint')} tone="violet" />
        <Stat icon={Sparkles} label={t('admin.bankFallback')} value={q.tasks ? `${Math.round((q.bank_fallback / q.tasks) * 100)}%` : '—'}
          hint={t('admin.bankFallbackHint', { gen: q.generated ?? 0, bank: q.bank_fallback ?? 0 })} />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title={t('admin.flagsTitle')}>
          {Object.keys(l.flags || {}).length === 0 ? <Empty>{t('admin.noFlags')}</Empty> : (
            <ul className="space-y-2 text-sm">
              {Object.entries(l.flags).map(([f, n]) => <li key={f} className="flex justify-between gap-3"><span className="text-slate-600">{flag(f)}</span><span className="font-semibold">{n}</span></li>)}
            </ul>
          )}
        </Panel>
        <Panel title={t('admin.stageBTitle')}>
          {!q.stage_b?.scored ? <Empty>{t('admin.noStageB')}</Empty> : (
            <>
              <p className="mb-3 text-xs text-slate-500">{t('admin.stageBIntro', { n: q.stage_b.scored, mean: q.stage_b.mean_score })}</p>
              <ul className="space-y-2 text-sm">
                {Object.entries(q.stage_b.decisions || {}).map(([d, n]) => (
                  <li key={d} className="flex justify-between gap-3"><span className="text-slate-600">{t(`admin.decision.${d}`)}</span><span className="font-semibold">{n}</span></li>
                ))}
                {Object.entries(q.stage_b.critical || {}).map(([c, n]) => (
                  <li key={c} className="flex justify-between gap-3 text-xs"><span className="text-slate-500">{t(`admin.critical.${c}`)}</span><span>{n}</span></li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-slate-400">{t('admin.similarityBackend', { b: Object.keys(q.similarity_backends || {}).join(', ') || '—' })}</p>
            </>
          )}
        </Panel>
        <Panel title={t('admin.gatesTitle')}>
          <p className="mb-3 text-xs text-slate-500">{t('admin.gatesIntro', { attempts: q.attempts ?? 0, bad: q.unparseable ?? 0 })}</p>
          <ul className="space-y-2 text-sm">
            {gates.map(([g, n]) => <li key={g} className="flex justify-between gap-3"><span className="text-slate-600">{t(`admin.gate.${g}`)}</span><span className="font-semibold">{n}</span></li>)}
          </ul>
        </Panel>
      </div>
    </div>
  );
}

export function SystemTab({ data }) {
  const { t, dateTime } = useFormat();
  const s = data.settings || {};
  return (
    <div className="space-y-6">
      <Panel title={t('admin.services')} right={<span className="text-xs text-slate-400">{t('admin.checkedAt', { time: dateTime(data.generated_at) })}</span>}>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Object.entries(data.health || {}).map(([name, state]) => (
            <div key={name} className="flex items-center justify-between rounded-xl border border-slate-200 p-4">
              <span className="flex items-center gap-2 font-semibold capitalize text-slate-800"><Server size={16} className="text-slate-400" />{name}</span>
              <span className={state === 'up' ? 'badge-green' : 'badge-red'}>{t(`admin.status.${state}`)}</span>
            </div>
          ))}
        </div>
        <p className="mt-4 text-xs text-slate-500">{t('admin.logsHint')} <code>hosting\logs</code> · <code>tools\research</code></p>
      </Panel>
      <Panel title={<span className="flex items-center gap-2"><Settings size={18} className="text-slate-400" />{t('admin.settings')}</span>}>
        <ul className="space-y-3 text-sm">
          <li className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-slate-600">{t('admin.billingMode')}</span>
            <span className={s.billing_dev_mode ? 'badge-amber' : 'badge-green'}>{s.billing_dev_mode ? t('admin.billingDemo') : t('admin.billingLive')}</span>
          </li>
          <li className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-slate-600">{t('admin.payhereMode')}</span>
            <span className={s.payhere_sandbox ? 'badge-amber' : 'badge-green'}>{s.payhere_sandbox ? t('admin.sandbox') : t('admin.live')}</span>
          </li>
        </ul>
        <p className="mt-4 text-xs text-slate-500">{t('admin.settingsHint')}</p>
      </Panel>
    </div>
  );
}
