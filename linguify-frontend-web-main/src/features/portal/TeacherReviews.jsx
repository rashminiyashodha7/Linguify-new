import React, { useEffect, useState } from 'react';
import { ClipboardCheck, FileText, Loader2, Send, CheckCircle2, Clock, ThumbsUp, Target, Dumbbell } from 'lucide-react';
import { fetchReviews, fetchReview, submitClassReview } from '../../api/portal';
import Dialog from '../../components/Dialog';
import { Initials } from '../../components/chat/Conversations';
import CoachingPanel from '../speaking/CoachingPanel';
import { useI18n } from '../../i18n';

const CRIT = ['fluency_coherence', 'lexical_resource', 'grammar'];

function Workspace({ id, onClose, onDone }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [parts, setParts] = useState({});
  const [fb, setFb] = useState({ overall: '', strengths: '', improve: '', practice: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!id) return;
    setData(null); setError(''); setParts({}); setFb({ overall: '', strengths: '', improve: '', practice: '' });
    fetchReview(id).then((r) => {
      setData(r.data);
      if (r.data.request.feedback) setFb({ ...fb, ...r.data.request.feedback });
    }).catch(() => setData(false));
  }, [id]);
  const rr = data?.request;
  const report = data?.report;
  const ielts = String(report?.pathway || '').toUpperCase().includes('IELTS');
  const save = async () => {
    setBusy(true); setError('');
    try {
      await submitClassReview(id, {
        feedback: fb,
        parts: Object.entries(parts).map(([pid, v]) => ({ id: pid, score: v.score === '' ? null : Number(v.score), note: v.note })),
      });
      onDone?.(); onClose();
    } catch (e) {
      setError(e.response?.data?.error || t('chat.failed'));
    }
    setBusy(false);
  };
  const setPart = (pid, key, value) => setParts((x) => ({ ...x, [pid]: { score: '', note: '', ...x[pid], [key]: value } }));

  return (
    <Dialog open={Boolean(id)} onClose={onClose} width="max-w-4xl" icon={ClipboardCheck}
      title={rr ? t('trv.title', { name: data.learner?.name }) : t('trv.loading')}
      subtitle={rr ? `${data.class_name} · ${rr.summary?.date} · ${report?.pathway || ''} · CEFR ${rr.summary?.level}` : ''}
      footer={rr && rr.status !== 'reviewed' && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-xs text-slate-500">{t('trv.footer')}</p>
          <button onClick={save} disabled={busy || !fb.overall.trim()} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}{t('trv.send')}</button>
        </div>
      )}>
      {data === null ? <div className="grid place-items-center py-16"><Loader2 className="animate-spin text-slate-400" /></div>
        : data === false ? <p>{t('chat.failed')}</p> : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-white p-3">
            <Initials name={data.learner?.name} />
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-slate-900">{data.learner?.name}{data.learner?.username && <span className="ml-1 text-sm font-normal text-slate-400">@{data.learner.username}</span>}</p>
              <p className="truncate text-xs text-slate-500">{data.learner?.email} · {data.learner?.role}</p>
            </div>
            <span className="text-right"><span className="block text-2xl font-bold text-slate-900">{report?.score}</span><span className="badge-brand">CEFR {report?.level}</span></span>
          </div>
          {rr.note && <div className="rounded-lg border border-slate-200 border-l-4 border-l-brand-600 bg-white p-3 text-sm text-slate-700"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t('trv.learnerAsks')}</p><p className="mt-1">{rr.note}</p></div>}
          {!report?.parts?.length && <p className="text-slate-500">{t('trv.noReport')}</p>}
          {(report?.parts || []).map((p) => (
            <section key={p.id} className="overflow-hidden rounded-xl border border-slate-200">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50 px-4 py-3">
                <h3 className="font-semibold text-slate-900">{t('cls.part', { n: String(p.part).replace('part_', '') })}</h3>
                <span className="flex flex-wrap items-center gap-2 text-sm">
                  {CRIT.filter((k) => p.criteria?.[k] !== undefined).map((k) => <span key={k} className="badge-gray">{t(`crit.${k}`)} {p.criteria[k]}</span>)}
                  <span className="badge-brand">AI {p.ai_score ?? p.score} · {p.level}</span>
                </span>
              </div>
              <div className="space-y-4 p-4">
                {p.question && <p className="whitespace-pre-line text-sm text-slate-700" lang="en"><strong>{t('dash.question')}:</strong> {p.question}</p>}
                {p.feedback && <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700" lang="en"><p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t('site.aiFeedback')}</p><p className="mt-1">{p.feedback}</p></div>}
                <details className="rounded-lg border border-slate-200 p-3">
                  <summary className="cursor-pointer text-sm font-semibold text-slate-800">{t('trv.answer')}</summary>
                  <div className="mt-3"><CoachingPanel coaching={p.coaching} transcript={p.transcript} compact /></div>
                </details>
                {rr.status !== 'reviewed' ? (
                  <div className="grid gap-2 sm:grid-cols-[10rem_1fr]">
                    <input type="number" step={ielts ? 0.5 : 1} min={0} max={ielts ? 9 : 100} className="input" value={parts[p.id]?.score ?? ''}
                      onChange={(e) => setPart(p.id, 'score', e.target.value)} placeholder={t('trv.yourScore', { scale: ielts ? '0–9' : '0–100' })} aria-label={t('trv.yourScore', { scale: ielts ? '0–9' : '0–100' })} />
                    <input className="input" maxLength={1000} value={parts[p.id]?.note ?? ''} onChange={(e) => setPart(p.id, 'note', e.target.value)}
                      placeholder={t('trv.partNote')} aria-label={t('trv.partNote')} />
                    <p className="text-xs text-slate-400 sm:col-span-2">{t('trv.scoreHint')}</p>
                  </div>
                ) : p.review && (
                  <p className="rounded-lg border border-emerald-200 bg-white p-3 text-sm text-slate-800">{t('trv.yourDecision', { score: p.review.score })} {p.review.note && `“${p.review.note}”`}</p>
                )}
              </div>
            </section>
          ))}
          <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="font-semibold text-slate-900">{t('trv.overallTitle')}</h3>
            <div>
              <label className="label" htmlFor="fb-overall">{t('cls.overall')} *</label>
              <textarea id="fb-overall" rows={3} maxLength={1500} disabled={rr.status === 'reviewed'} className="input resize-y" value={fb.overall || ''} onChange={(e) => setFb({ ...fb, overall: e.target.value })} />
            </div>
            <div className="grid gap-3 sm:grid-cols-3">
              {[['strengths', ThumbsUp], ['improve', Target], ['practice', Dumbbell]].map(([k, Icon]) => (
                <div key={k}>
                  <label className="label flex items-center gap-1.5" htmlFor={`fb-${k}`}><Icon size={14} />{t(`cls.fb.${k}`)}</label>
                  <textarea id={`fb-${k}`} rows={3} maxLength={800} disabled={rr.status === 'reviewed'} className="input resize-y text-sm" value={fb[k] || ''} onChange={(e) => setFb({ ...fb, [k]: e.target.value })} />
                </div>
              ))}
            </div>
          </section>
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        </div>
      )}
    </Dialog>
  );
}

/** Assessments learners shared with this teacher for a review (waiting first). */
export default function TeacherReviews({ initial, onCount }) {
  const { t } = useI18n();
  const [rows, setRows] = useState(null);
  const [open, setOpen] = useState(initial || null);
  const [filter, setFilter] = useState('waiting');
  const load = () => fetchReviews().then((r) => {
    setRows(r.data.requests);
    onCount?.(r.data.requests.filter((x) => x.status === 'waiting').length);
  }).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  const shown = (rows || []).filter((r) => filter === 'all' || r.status === filter);
  return (
    <div className="card p-5 sm:p-6">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
        <h2 className="section-title flex items-center gap-2"><ClipboardCheck className="h-5 w-5 text-slate-500" />{t('trv.listTitle')}</h2>
        <div className="flex gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1 text-sm">
          {['waiting', 'reviewed', 'all'].map((k) => (
            <button key={k} onClick={() => setFilter(k)} className={`rounded-md px-3 py-1.5 font-medium ${filter === k ? 'bg-white text-slate-900 shadow-sm ring-1 ring-slate-200' : 'text-slate-600 hover:text-slate-900'}`}>
              {t(`trv.f.${k}`)}{k === 'waiting' && rows ? ` (${rows.filter((x) => x.status === 'waiting').length})` : ''}
            </button>
          ))}
        </div>
      </div>
      <p className="mb-4 text-sm text-slate-500">{t('trv.listText')}</p>
      {rows === null ? <div className="space-y-2">{[0, 1].map((i) => <div key={i} className="skeleton h-16" />)}</div>
        : shown.length === 0 ? <div className="rounded-lg border border-dashed border-slate-300 py-8 text-center text-sm text-slate-500">{t('trv.none')}</div> : (
        <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
          {shown.map((r) => (
            <li key={r.id}>
              <button onClick={() => setOpen(r.id)} className="flex w-full flex-wrap items-center gap-3 px-3 py-3 text-left transition-colors hover:bg-slate-50">
                <Initials name={r.learner?.name} />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-slate-900">{r.learner?.name}{r.learner?.username && <span className="ml-1 text-xs font-normal text-slate-400">@{r.learner.username}</span>}</span>
                  <span className="block truncate text-xs text-slate-500">{r.class_name} · {t('cls.assessmentOf', { date: r.summary?.date })} · CEFR {r.summary?.level}{r.note ? ` · “${r.note.slice(0, 60)}”` : ''}</span>
                </span>
                {r.status === 'waiting' ? <span className="badge-amber"><Clock size={12} />{t('cls.st.waiting')}</span> : <span className="badge-green"><CheckCircle2 size={12} />{t('cls.st.reviewed')}</span>}
                <FileText size={16} className="text-slate-400" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <Workspace id={open} onClose={() => setOpen(null)} onDone={load} />
    </div>
  );
}
