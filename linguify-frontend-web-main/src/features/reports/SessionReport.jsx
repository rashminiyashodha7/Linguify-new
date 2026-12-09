import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2, CalendarDays, Lock, MessageSquareText, Target, ArrowRight, Ruler, UserCheck, ThumbsUp, Dumbbell, Sparkles } from 'lucide-react';
import { useI18n } from '../../i18n';
import AppShell, { Breadcrumbs } from '../../components/AppShell';
import { Logo, LanguageSwitcher } from '../../components/Brand';
import CoachingPanel from '../speaking/CoachingPanel';
import PronunciationCard from '../speaking/PronunciationCard';
import { fmtScore } from '../learner/LearnerInsights';
import { fetchSessionReport, sessionReportPdf } from '../../api/learning';
import { fetchCandidateSession, candidateSessionPdf, fetchPublicSession, publicSessionPdf, fetchReviews } from '../../api/portal';
import ShareForReview from '../learner/ShareForReview';
import { PdfButton } from './download';
import { CRITERIA } from './ProgressCharts';

const PART_TITLE = { general: ['speak.p1', 'speak.p2', 'speak.p3'], workplace: ['wps.p1', 'wps.p2', 'wps.p3'] };

function Criteria({ criteria }) {
  const { t } = useI18n();
  if (!criteria || !Object.keys(criteria).length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {CRITERIA.filter((k) => criteria[k] !== undefined).map((k) => <span key={k} className="badge-gray !text-sm">{t(`crit.${k}`)} {criteria[k]}</span>)}
      {typeof criteria.pronunciation === 'number' && <span className="badge-amber !text-sm">{t('crit.pronunciation')} {criteria.pronunciation} · {t('ux.pr.indicative')}</span>}
    </div>
  );
}

/** A teacher's decision on one answer: who reviewed it and when, the AI score and the teacher's score, the note. */
function TeacherNote({ p, pathway }) {
  const { t } = useI18n();
  const r = p.review || {};
  const changed = r.score != null && r.ai_score != null && Number(r.score) !== Number(r.ai_score);
  return (
    <div className="rounded-xl border border-emerald-200 bg-white p-4 text-sm">
      <p className="flex flex-wrap items-center gap-2 font-semibold text-emerald-800">
        <UserCheck size={16} />{t('rev.by', { name: r.by || t('dash.teacher') })}
        {r.at && <span className="font-normal text-emerald-700">· {new Date(r.at).toLocaleDateString()}</span>}
      </p>
      <p className="mt-1.5 text-slate-700">
        {changed ? t('rev.changed', { ai: fmtScore(p.ai_score, pathway), score: fmtScore(p.score, pathway) })
          : t('rev.confirmed', { score: fmtScore(p.score, pathway) })}
      </p>
      {(r.note || p.review_note) && <p className="mt-2 whitespace-pre-wrap rounded-lg bg-white p-3 text-slate-800">“{r.note || p.review_note}”</p>}
    </div>
  );
}

/** The teachers' overall reviews of this assessment (learner view), and the option to ask for one. */
function ClassReviews({ sessionId }) {
  const { t } = useI18n();
  const [rows, setRows] = useState([]);
  const load = () => fetchReviews({ session_id: sessionId }).then((r) => setRows((r.data.requests || []).filter((x) => x.status === 'reviewed'))).catch(() => {});
  useEffect(() => { load(); }, [sessionId]);
  return (
    <div className="space-y-4">
      {rows.map((r) => (
        <section key={r.id} className="card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-emerald-100 bg-emerald-50 px-5 py-3">
            <p className="flex items-center gap-2 font-bold text-emerald-900"><UserCheck size={18} />{t('rev.title', { name: r.teacher?.name })}</p>
            <span className="text-sm text-emerald-800">{r.class_name} · {new Date(r.reviewed_at).toLocaleDateString()}</span>
          </div>
          <div className="space-y-4 p-5">
            <p className="flex gap-2 whitespace-pre-wrap leading-relaxed text-slate-800"><Sparkles size={17} className="mt-1 shrink-0 text-emerald-600" />{r.feedback?.overall}</p>
            <div className="grid gap-3 sm:grid-cols-3">
              {[['strengths', ThumbsUp, 'text-emerald-600'], ['improve', Target, 'text-amber-600'], ['practice', Dumbbell, 'text-brand-600']].map(([k, Icon, c]) => r.feedback?.[k] && (
                <div key={k} className="rounded-xl border border-slate-200 p-3 text-sm">
                  <p className={`flex items-center gap-1.5 font-semibold ${c}`}><Icon size={15} />{t(`cls.fb.${k}`)}</p>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">{r.feedback[k]}</p>
                </div>
              ))}
            </div>
            {r.feedback?.changed_scores?.length > 0 && (
              <p className="text-xs text-slate-500">{t('rev.scoresChanged', { list: r.feedback.changed_scores.map((c) => `${String(c.part).replace('part_', 'Part ')}: ${c.from} → ${c.to}`).join(', ') })}</p>
            )}
          </div>
        </section>
      ))}
      <ShareForReview sessionId={sessionId} compact onDone={load} />
    </div>
  );
}

function Part({ p, track, pathway, detailed }) {
  const { t } = useI18n();
  const idx = Number(String(p.part || '').replace('part_', '')) - 1;
  const title = (PART_TITLE[track] || PART_TITLE.general)[idx];
  const m = p.metrics || {};
  const intel = p.audit?.intelligibility;
  return (
    <section className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 bg-slate-50 px-5 py-4">
        <h2 className="text-lg font-bold text-slate-900">{title ? t(title) : p.part}</h2>
        <span className="flex items-center gap-2">
          <span className="text-2xl font-bold text-slate-900">{fmtScore(p.score, pathway)}</span>
          <span className="badge-brand">CEFR {p.level}</span>
        </span>
      </div>
      <div className="space-y-5 p-5 sm:p-6">
        <Criteria criteria={p.criteria} />
        {p.reviewed && <TeacherNote p={p} pathway={pathway} />}
        {!p.reviewed && p.needs_review && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{t('dash.awaitingReview')}</p>}
        {!detailed ? null : (
          <>
            {p.competencies?.length > 0 && <p className="text-xs text-sky-700">{t('wp.evidenceFor', { list: p.competencies.map((c) => t(`wp.c.${c}`)).join(', ') })}</p>}
            {p.question && (
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{t('dash.question')}</div>
                <p className="mt-1 whitespace-pre-line text-slate-800" lang="en">{p.question}</p>
              </div>
            )}
            {(p.feedback || p.weakness || p.next_step) && (
              <div className="space-y-3">
                {p.feedback && <blockquote className="rounded-xl border border-slate-200 border-l-4 border-l-brand-600 bg-white p-4 text-slate-700" lang="en">“{p.feedback}”</blockquote>}
                <div className="grid gap-3 text-sm sm:grid-cols-2">
                  {p.weakness && <div className="rounded-xl border border-slate-200 p-4"><div className="flex items-center gap-1.5 font-semibold text-slate-900"><Target size={15} />{t('speak.focusOn')}</div><p className="mt-1 text-slate-600" lang="en">{p.weakness}</p></div>}
                  {p.next_step && <div className="rounded-xl border border-slate-200 p-4"><div className="flex items-center gap-1.5 font-semibold text-slate-900"><ArrowRight size={15} />{t('speak.nextStep')}</div><p className="mt-1 text-slate-600" lang="en">{p.next_step}</p></div>}
                </div>
              </div>
            )}
            <PronunciationCard data={p.audit?.pronunciation} />
            <CoachingPanel coaching={p.coaching} transcript={p.transcript} />
            {(m.word_count !== undefined || intel) && (
              <p className="flex gap-2 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                <Ruler size={14} className="mt-0.5 shrink-0" />
                <span>
                  {m.word_count !== undefined && t('speak.measured', { words: m.word_count, wpm: m.speech_rate_wpm, pauses: m.silent_pauses, fillers: m.filled_pauses })}
                  {m.mtld ? `, MTLD ${m.mtld}` : ''}{m.word_count !== undefined ? '. ' : ''}
                  {intel?.label && !p.audit?.pronunciation && t('speak.clarity', { label: intel.label })}
                </span>
              </p>
            )}
          </>
        )}
      </div>
    </section>
  );
}

/** One session in full: the summary, then Parts 1, 2 and 3, each with its question, answer with corrections,
 *  model answer, vocabulary, delivery profile and the feedback given after the part. */
export function SessionReportView({ report, pdf, mode }) {
  const { t } = useI18n();
  const track = report.track || 'general';
  const pathway = report.pathway;
  const detailed = report.detail_available;
  return (
    <div className="space-y-6">
      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="flex items-center gap-2 text-sm text-slate-500"><CalendarDays size={16} />{report.date} · {t('rep.day', { n: report.day })} · {t('rep.session', { n: report.n })}</p>
              <h1 className="mt-2 text-2xl font-semibold text-slate-900">{t('rep.title')}</h1>
              <p className="mt-1 text-sm text-slate-600">{t(track === 'workplace' ? 'rep.trackWorkplace' : 'rep.trackGeneral')} · {pathway}</p>
            </div>
            <div className="text-right">
              <div className="text-4xl font-bold tracking-tight text-slate-900">{fmtScore(report.score, pathway)}</div>
              <span className="badge-brand mt-1 !text-sm">CEFR {report.level}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4 p-5">
          <div className="space-y-2 text-sm text-slate-600">
            <p>{t('rep.partsAnswered')}: <strong>{report.parts_completed} / 3</strong>{report.target_level ? ` · ${t('rep.aimedAt')}: CEFR ${report.target_level}` : ''}</p>
            <Criteria criteria={report.criteria} />
          </div>
          {pdf && detailed && <PdfButton make={pdf} filename={`linguify-session-${report.date}.pdf`} className="btn-primary" />}
        </div>
      </div>
      {!detailed && (
        <p className="flex gap-2 rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600"><Lock size={16} className="mt-0.5 shrink-0" />{t('rep.olderThan', { years: Math.round((report.report_window_days || 730) / 365) })}</p>
      )}
      {mode === 'learner' && <ClassReviews sessionId={report.session_id} />}
      {(report.parts || []).map((p) => <Part key={p.id} p={p} track={track} pathway={pathway} detailed={detailed} />)}
      <p className="text-xs text-slate-400">{t('common.estimateNote')}</p>
    </div>
  );
}

/** /report/:sessionId (learner), /recruiter/candidate/:userId/report/:sessionId, /p/:token/report/:sessionId */
export default function SessionReportPage({ mode = 'learner' }) {
  const { sessionId, userId, token } = useParams();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [state, setState] = useState({ loading: true, report: null, error: '' });

  const load = mode === 'recruiter' ? () => fetchCandidateSession(userId, sessionId)
    : mode === 'public' ? () => fetchPublicSession(token, sessionId) : () => fetchSessionReport(sessionId);
  const pdf = mode === 'recruiter' ? () => candidateSessionPdf(userId, sessionId)
    : mode === 'public' ? () => publicSessionPdf(token, sessionId) : () => sessionReportPdf(sessionId);
  const back = mode === 'recruiter' ? `/recruiter/candidate/${userId}` : mode === 'public' ? `/p/${token}` : '/dashboard';

  useEffect(() => {
    load().then((r) => setState({ loading: false, report: r.data, error: '' }))
      .catch((e) => setState({ loading: false, report: null, error: e.response?.data?.error || t('rep.notFound') }));
  }, [sessionId, userId, token]);

  const content = (
    <div className="mx-auto max-w-4xl space-y-5">
      {mode === 'public'
        ? <button onClick={() => (window.history.length > 1 ? navigate(-1) : navigate(back))} className="btn-ghost !px-2"><ArrowLeft size={17} />{t('rep.back')}</button>
        : <Breadcrumbs items={mode === 'recruiter'
          ? [{ label: t('site.crumbRecruiter'), to: '/portal' }, { label: t('site.crumbCandidate'), to: back }, { label: state.report?.date || t('rep.title') }]
          : [{ label: t('site.crumbReports'), to: '/dashboard' }, { label: state.report?.date ? `${t('rep.title')} · ${state.report.date}` : t('rep.title') }]} />}
      {state.loading && <div className="grid place-items-center py-24"><Loader2 className="animate-spin text-brand-600" size={40} /></div>}
      {!state.loading && state.error && <div className="card flex items-center gap-3 p-8 text-slate-600"><MessageSquareText size={20} />{state.error}</div>}
      {state.report && <SessionReportView report={state.report} pdf={pdf} mode={mode} />}
    </div>
  );
  if (mode === 'public') {
    return (
      <div className="min-h-screen bg-slate-50">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-4"><Logo to="/" /><LanguageSwitcher compact /></div>
        </header>
        <main className="px-4 py-8">{content}</main>
      </div>
    );
  }
  return <AppShell>{content}</AppShell>;
}
