import React, { useEffect, useMemo, useState } from 'react';
import { BookOpen, Search, Sparkles, CheckCircle2, XCircle } from 'lucide-react';
import { fetchBanks, fetchRecentQuestions } from '../../api/admin';
import { Panel, Segmented, Empty, Loading, Notice, Stat, useFormat, LEVEL_BADGE } from './ui';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const PAGE = 40;

// Flattens the three banks into one searchable list
function flatten(banks) {
  const items = [];
  (banks.part_1 || []).forEach((topic, ti) => topic.questions.forEach((q, qi) =>
    items.push({ id: `1-${ti}-${qi}`, part: 'part_1', group: topic.topic, text: q.q, level: q.level })));
  (banks.part_2 || []).forEach((c, i) =>
    items.push({ id: `2-${i}`, part: 'part_2', group: null, text: c.cue, bullets: c.bullets, closing: c.closing }));
  (banks.part_3 || []).forEach((q, i) =>
    items.push({ id: `3-${i}`, part: 'part_3', group: q.theme, text: q.q }));
  return items;
}

function BankBrowser() {
  const { t, part } = useFormat();
  const [banks, setBanks] = useState(null);
  const [filter, setFilter] = useState({ part: 'part_1', level: '', q: '' });
  const [limit, setLimit] = useState(PAGE);
  useEffect(() => { fetchBanks().then((r) => setBanks(r.data)).catch(() => setBanks(false)); }, []);
  const all = useMemo(() => (banks ? flatten(banks) : []), [banks]);
  useEffect(() => setLimit(PAGE), [filter]);

  if (banks === false) return <Notice tone="red">{t('admin.serviceDown')}</Notice>;
  if (!banks) return <Loading />;
  const needle = filter.q.trim().toLowerCase();
  const shown = all.filter((i) => i.part === filter.part && (!filter.level || i.level === filter.level)
    && (!needle || `${i.text} ${i.group || ''} ${(i.bullets || []).join(' ')}`.toLowerCase().includes(needle)));
  const counts = { part_1: all.filter((i) => i.part === 'part_1').length, part_2: all.filter((i) => i.part === 'part_2').length, part_3: all.filter((i) => i.part === 'part_3').length };

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented value={filter.part} onChange={(v) => setFilter((f) => ({ ...f, part: v, level: '' }))} options={
          ['part_1', 'part_2', 'part_3'].map((p) => ({ value: p, label: part(p), count: counts[p] }))} />
        {filter.part === 'part_1' && (
          <select className="input w-auto" value={filter.level} onChange={(e) => setFilter((f) => ({ ...f, level: e.target.value }))} aria-label={t('admin.level')}>
            <option value="">{t('admin.allLevels')}</option>{LEVELS.map((l) => <option key={l}>{l}</option>)}
          </select>
        )}
        <div className="relative min-w-[14rem] flex-1">
          <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
          <input className="input pl-10" placeholder={t('admin.searchQuestions')} value={filter.q} onChange={(e) => setFilter((f) => ({ ...f, q: e.target.value }))} />
        </div>
      </div>
      <p className="mb-3 text-xs text-slate-500">{t('admin.questionsShown', { n: shown.length })}</p>
      {shown.length === 0 ? <Empty>{t('admin.noQuestions')}</Empty> : (
        <ul className="divide-y divide-slate-100 text-sm">
          {shown.slice(0, limit).map((i) => (
            <li key={i.id} className="py-3">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  {i.group && <div className="mb-0.5 text-xs font-semibold uppercase tracking-wider text-slate-400">{i.group}</div>}
                  <div className="text-slate-800">{i.text}</div>
                  {i.bullets && (
                    <ul className="mt-1 list-disc pl-5 text-slate-500">{i.bullets.map((b) => <li key={b}>{b}</li>)}</ul>
                  )}
                </div>
                {i.level && <span className={LEVEL_BADGE[i.level] || 'badge-gray'}>{i.level}</span>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {shown.length > limit && <div className="mt-4 text-center"><button onClick={() => setLimit((l) => l + PAGE)} className="btn-secondary btn-sm">{t('admin.showMore')}</button></div>}
    </>
  );
}

function RecentQuestions({ stats }) {
  const { t, dateTime, part } = useFormat();
  const [source, setSource] = useState('');
  const [rows, setRows] = useState(null);
  useEffect(() => {
    setRows(null);
    fetchRecentQuestions(source ? { source, limit: 60 } : { limit: 60 }).then((r) => setRows(r.data.tasks)).catch(() => setRows(false));
  }, [source]);
  const q = stats || {};
  return (
    <>
      <div className="mb-5 grid gap-4 sm:grid-cols-3">
        <Stat icon={Sparkles} label={t('admin.generated')} value={q.generated ?? '—'} tone="violet" />
        <Stat icon={BookOpen} label={t('admin.fromBank')} value={q.bank_fallback ?? '—'} />
        <Stat icon={CheckCircle2} label={t('admin.sessionsCompleted')} value={q.sessions != null ? `${q.completed}/${q.sessions}` : '—'} tone="green" />
      </div>
      <div className="mb-4 flex justify-end">
        <Segmented value={source} onChange={setSource} options={[
          { value: '', label: t('admin.all') }, { value: 'generated', label: t('admin.source.generated') }, { value: 'bank_fallback', label: t('admin.source.bank_fallback') },
        ]} />
      </div>
      {rows === false ? <Notice tone="red">{t('admin.serviceDown')}</Notice> : !rows ? <Loading /> : rows.length === 0 ? <Empty>{t('admin.noQuestions')}</Empty> : (
        <ul className="space-y-3 text-sm">
          {rows.map((r, i) => (
            <li key={`${r.session_id}-${r.part}-${i}`} className="rounded-xl border border-slate-200 p-4">
              <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
                <span className="badge-gray">{part(r.part)}</span>
                {r.target_level && <span className={LEVEL_BADGE[r.target_level] || 'badge-gray'}>{r.target_level}</span>}
                <span className={r.source === 'generated' ? 'badge-brand' : 'badge-gray'}>{t(`admin.source.${r.source}`)}</span>
                <span className="text-slate-400">{r.pathway} · {dateTime(r.created_at)} · {t('admin.attemptsN', { n: r.attempts })}</span>
                {r.failed_gates.length > 0
                  ? <span className="badge-amber"><XCircle size={12} />{r.failed_gates.map((g) => t(`admin.gate.${g}`)).join(', ')}</span>
                  : r.attempts > 0 && <span className="badge-green"><CheckCircle2 size={12} />{t('admin.gatesPassed')}</span>}
                {r.quality_score != null && (
                  <span className={r.quality_score >= 80 ? 'badge-green' : r.quality_score >= 65 ? 'badge-amber' : 'badge-red'}
                    title={Object.entries(r.quality_criteria || {}).map(([k, v]) => `${t(`admin.qc.${k}`)}: ${Math.round(v * 100)}`).join(' · ')}>
                    {t('admin.qualityScore', { score: Math.round(r.quality_score) })}
                  </span>
                )}
              </div>
              {r.topic && <div className="mb-1 font-semibold text-slate-900">{r.topic}</div>}
              <ul className="list-disc space-y-0.5 pl-5 text-slate-700">{String(r.question || '').split(' | ').filter(Boolean).map((line, k) => <li key={k}>{line}</li>)}</ul>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export default function QuestionsTab({ stats }) {
  const { t } = useFormat();
  const [view, setView] = useState('recent');
  return (
    <Panel title={<span className="flex items-center gap-2"><BookOpen size={20} className="text-brand-600" />{t('admin.tabQuestions')}</span>} right={
      <Segmented value={view} onChange={setView} options={[{ value: 'recent', label: t('admin.recentQuestions') }, { value: 'bank', label: t('admin.questionBank') }]} />}>
      <p className="-mt-2 mb-4 text-sm text-slate-500">{view === 'bank' ? t('admin.bankIntro') : t('admin.recentIntro')}</p>
      {view === 'bank' ? <BankBrowser /> : <RecentQuestions stats={stats} />}
    </Panel>
  );
}
