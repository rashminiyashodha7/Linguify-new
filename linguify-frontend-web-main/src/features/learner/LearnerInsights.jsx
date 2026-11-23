import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid } from 'recharts';
import { Trophy, Activity, FileSearch, Shield, MessageSquare, CheckCircle2, Lock, Eye, EyeOff } from 'lucide-react';
import { getPrivacy, setPrivacy } from '../../api/auth';
import { fetchMyInquiries } from '../../api/portal';
import { useI18n } from '../../i18n';

export const CRITERIA = ['fluency_coherence', 'lexical_resource', 'grammar'];
export const fmtScore = (score, pathway) => (score === null || score === undefined ? '—'
  : String(pathway || '').toUpperCase().includes('IELTS') ? Number(score).toFixed(1) : String(score));
const partNo = (part) => String(part || '').replace('part_', '');
const COLORS = { fluency_coherence: '#4f46e5', lexical_resource: '#8b5cf6', grammar: '#10b981' };

export function CardTitle({ icon: Icon, color = 'text-brand-600', children, right }) {
  return (
    <div className="flex items-center justify-between gap-3 mb-5">
      <div className="flex items-center gap-2.5">
        <span className={`grid h-9 w-9 place-items-center rounded-xl bg-slate-50 ${color}`}><Icon size={19} /></span>
        <h2 className="section-title">{children}</h2>
      </div>
      {right}
    </div>
  );
}

// Improvement index (normalised gain) and the criterion trends behind it
export function CriterionProgress({ data, isIELTS }) {
  const { t } = useI18n();
  const gain = data.improvement_index;
  const rows = (data.history || []).map((s) => ({ date: s.date, ...s.criteria }));
  const hasData = rows.some((r) => Object.keys(r).length > 1);
  return (
    <div className="card card-pad">
      <CardTitle icon={Activity} right={gain ? (
        <span className="text-right" title={gain.formula}>
          <span className="block text-xs text-slate-500">{t('dash.improvementIndex')}</span>
          <span className={`text-lg font-bold ${gain.value >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
            {gain.value >= 0 ? '+' : ''}{Math.round(gain.value * 100)}%
          </span>
          <span className="text-xs text-slate-400"> ({gain.first} → {gain.latest})</span>
        </span>
      ) : null}>{t('dash.criterionProgress')}</CardTitle>
      {hasData ? (
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ left: -20, right: 8 }}>
              <CartesianGrid stroke="#f1f5f9" vertical={false} />
              <XAxis dataKey="date" stroke="#94a3b8" fontSize={12} />
              <YAxis domain={isIELTS ? [0, 9] : [0, 100]} stroke="#94a3b8" fontSize={12} />
              <Tooltip contentStyle={{ borderRadius: 12, borderColor: '#e2e8f0' }} />
              <Legend />
              {CRITERIA.map((k) => (
                <Line key={k} type="monotone" dataKey={k} name={t(`crit.${k}`)} stroke={COLORS[k]} strokeWidth={2.5} dot={{ r: 3 }} connectNulls />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : <p className="py-10 text-center text-sm text-slate-500">{t('dash.criteriaEmpty')}</p>}
      <div className="mt-4 space-y-1 text-sm text-slate-600">
        {!gain && <p>{t('dash.improvementNeedsTwo')}</p>}
        {data.weakest_criterion && <p>{t('dash.focusArea', { criterion: t(`crit.${data.weakest_criterion}`) })}</p>}
      </div>
    </div>
  );
}

// Professional milestones (thesis 3.6.6): each reflects real practice or growth, not points
export function Milestones({ items }) {
  const { t } = useI18n();
  return (
    <div className="card card-pad">
      <CardTitle icon={Trophy} color="text-amber-500">{t('dash.milestones')}</CardTitle>
      <ul className="space-y-2">
        {(items || []).map((a) => (
          <li key={a.id} className={`flex items-start gap-3 rounded-xl p-2.5 ${a.earned ? 'bg-amber-50' : 'opacity-55'}`}>
            {a.earned ? <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-amber-500" /> : <Lock size={18} className="mt-0.5 shrink-0 text-slate-400" />}
            <div>
              <div className="text-sm font-semibold text-slate-900">{t(`ms.${a.id}`)}</div>
              <div className="text-xs text-slate-500">{t(`ms.${a.id}Text`)}</div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

// The learner's own score records: question, transcript, criteria, measurements and any teacher review
export function ScoreRecords({ history, pathway }) {
  const { t } = useI18n();
  const parts = (history || []).slice().reverse().flatMap((s) => s.breakdown.map((p) => ({ ...p, date: s.date })));
  return (
    <div className="card card-pad">
      <CardTitle icon={FileSearch} color="text-cyan-600">{t('dash.scoreRecords')}</CardTitle>
      {parts.length === 0 ? <p className="py-6 text-center text-sm text-slate-500">{t('dash.noAnswers')}</p> : (
        <div className="space-y-2 max-h-[30rem] overflow-y-auto pr-1">
          {parts.map((p) => (
            <details key={p.id} className="group rounded-xl border border-slate-200 bg-white open:bg-slate-50/60">
              <summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-2 p-3.5 text-sm">
                <span className="text-slate-700">
                  <span className="font-semibold">{p.date}</span> · {t('dash.part', { n: partNo(p.part) })}
                </span>
                <span className="flex items-center gap-2">
                  {p.reviewed && <span className="badge-green">{t('dash.teacherReviewed')}</span>}
                  {!p.reviewed && p.needs_review && <span className="badge-amber">{t('dash.awaitingReview')}</span>}
                  <span className="font-bold text-brand-700">{fmtScore(p.score, pathway)}</span>
                </span>
              </summary>
              <div className="space-y-2.5 px-3.5 pb-4 text-sm text-slate-700">
                {p.question && <p><span className="font-medium text-slate-500">{t('dash.question')}:</span> {p.question}</p>}
                {p.transcript && (
                  <p className="rounded-lg bg-white p-3 ring-1 ring-slate-200 whitespace-pre-wrap">
                    <span className="font-medium text-slate-500">{t('dash.whatWeHeard')}:</span> {p.transcript}
                  </p>
                )}
                {p.criteria && (
                  <div className="flex flex-wrap gap-2">
                    {CRITERIA.map((k) => <span key={k} className="badge-gray">{t(`crit.${k}`)} {p.criteria[k] ?? '—'}</span>)}
                  </div>
                )}
                {p.metrics && (
                  <p className="text-xs text-slate-500">
                    {[t('dash.words', { n: p.metrics.word_count }), t('dash.wpm', { n: p.metrics.speech_rate_wpm }),
                      t('dash.pauses', { n: p.metrics.silent_pauses }), t('dash.fillers', { n: p.metrics.filled_pauses })].join(' · ')}
                  </p>
                )}
                {p.feedback && <p className="italic text-slate-600">“{p.feedback}”</p>}
                {p.reviewed && <p className="text-emerald-700">{t('dash.teacherReview', { ai: fmtScore(p.ai_score, pathway), score: fmtScore(p.score, pathway) })} {p.review_note}</p>}
                {p.audit?.prompt_version && <p className="text-[11px] text-slate-400">{p.audit.model} · {p.audit.prompt_version} · {p.audit.asr_model}</p>}
              </div>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}

// Consent: recruiters see the learner only after an explicit opt-in
export function PrivacyCard() {
  const { t } = useI18n();
  const [state, setState] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { getPrivacy().then((r) => setState(r.data)).catch(() => setState(null)); }, []);
  if (!state) return null;
  const toggle = async () => {
    setError('');
    try {
      setState((await setPrivacy(!state.recruiter_visible)).data);
    } catch (e) {
      setError(e.response?.data?.error || 'Could not change the setting.');
    }
  };
  return (
    <div className="card card-pad">
      <CardTitle icon={Shield} color="text-emerald-600">{t('dash.privacy')}</CardTitle>
      {state.can_share ? (
        <>
          <div className={`mb-3 flex items-center gap-2 text-sm font-semibold ${state.recruiter_visible ? 'text-emerald-700' : 'text-slate-600'}`}>
            {state.recruiter_visible ? <Eye size={16} /> : <EyeOff size={16} />}
            {state.recruiter_visible ? t('dash.visible') : t('dash.hidden')}
          </div>
          <p className="text-sm text-slate-500 mb-4">{t('dash.privacyText')}</p>
          <button onClick={toggle} className={state.recruiter_visible ? 'btn-secondary w-full' : 'btn-success w-full'}>
            {state.recruiter_visible ? t('dash.hide') : t('dash.share')}
          </button>
        </>
      ) : <p className="text-sm text-slate-500">{t('dash.schoolHidden')}</p>}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

// Teachers' replies to the learner's messages
export function TeacherReplies() {
  const { t } = useI18n();
  const [items, setItems] = useState([]);
  useEffect(() => { fetchMyInquiries().then((r) => setItems(r.data.inquiries || [])).catch(() => setItems([])); }, []);
  if (items.length === 0) return null;
  return (
    <div className="card card-pad">
      <CardTitle icon={MessageSquare}>{t('dash.messages')}</CardTitle>
      <div className="space-y-3 max-h-[22rem] overflow-y-auto pr-1">
        {items.map((i) => (
          <div key={i.id} className="rounded-xl border border-slate-200 p-3.5 text-sm">
            <div className="font-semibold text-slate-900">{i.subject}</div>
            <p className="mt-1 text-slate-600">{i.message}</p>
            {i.reply
              ? <p className="mt-2 rounded-lg bg-emerald-50 p-2.5 text-emerald-800"><strong>{t('dash.teacher')}:</strong> {i.reply}</p>
              : <p className="mt-2 text-xs text-slate-400">{t('dash.noReply')}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
