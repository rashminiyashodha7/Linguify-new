import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  GraduationCap, KeyRound, CheckCircle2, BadgeCheck, MessageSquare, ClipboardCheck, LogOut, Plus, Users, Clock,
  FileText, Loader2, ArrowRight, ShieldCheck, Undo2, Sparkles, ThumbsUp, Target, Dumbbell, UserPlus,
} from 'lucide-react';
import AppShell, { PageHeader } from '../../components/AppShell';
import Dialog from '../../components/Dialog';
import Conversations, { Initials } from '../../components/chat/Conversations';
import { fetchMyClasses, fetchReviews, fetchReview, withdrawReview } from '../../api/portal';
import { joinClass, leaveClass } from '../../api/auth';
import { FindTeacherDialog, MyJoinRequests } from './JoinRequests';
import { BANNERS } from '../../assets/images';
import { useI18n } from '../../i18n';

const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : '');

/** Join a class with the code the teacher gave (or that arrived in the invitation e-mail). */
export function JoinClassDialog({ open, onClose, onJoined, initialCode = '' }) {
  const { t } = useI18n();
  const [code, setCode] = useState(initialCode);
  const [state, setState] = useState({ loading: false, error: null, success: null });
  useEffect(() => { if (open) { setCode(initialCode); setState({ loading: false, error: null, success: null }); } }, [open, initialCode]);
  const submit = async (e) => {
    e.preventDefault();
    setState({ loading: true, error: null, success: null });
    try {
      const res = await joinClass(code.trim());
      setState({ loading: false, error: null, success: res.data.message });
      onJoined?.();
      setTimeout(onClose, 1400);
    } catch (err) {
      setState({ loading: false, error: err.response?.data?.error || t('cls.joinFailed'), success: null });
    }
  };
  return (
    <Dialog open={open} onClose={onClose} title={t('dash.joinTitle')} subtitle={t('dash.joinText')} icon={KeyRound} width="max-w-md">
      <form onSubmit={submit} className="space-y-4">
        <label className="label" htmlFor="join-code">{t('dash.joinCode')}</label>
        <input id="join-code" autoFocus maxLength={10} value={code} onChange={(e) => setCode(e.target.value.toUpperCase().replace(/\s/g, ''))} required
          className="input text-center font-mono text-2xl tracking-[0.35em] uppercase" placeholder="ABC123" autoComplete="off" />
        {state.error && <p className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700" role="alert">{state.error}</p>}
        {state.success && <p className="flex items-center gap-2 rounded-lg bg-emerald-50 p-2.5 text-sm text-emerald-700"><CheckCircle2 size={16} />{state.success}</p>}
        <p className="text-xs leading-relaxed text-slate-500">{t('cls.joinPrivacy')}</p>
        <button disabled={state.loading || !code.trim()} className="btn-primary w-full">{state.loading ? t('dash.joining') : t('dash.joinButton')}</button>
      </form>
    </Dialog>
  );
}

export function TeacherBadge({ teacher, small }) {
  const { t } = useI18n();
  if (!teacher?.verified) return <span className={`badge-gray ${small ? '!text-[11px]' : ''}`}>{t('cls.notVerified')}</span>;
  return <span className={`badge-green ${small ? '!text-[11px]' : ''}`}><BadgeCheck size={13} />{t('cls.verified')}</span>;
}

function ClassCard({ c, onMessage, onReviews, onLeave }) {
  const { t } = useI18n();
  return (
    <div className="card card-pad flex flex-col">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-lg font-bold text-slate-900">{c.class_name}</h3>
          <p className="mt-0.5 font-mono text-xs text-slate-400">{c.class_code} · {t('cls.joined', { date: fmtDate(c.joined_at) })}</p>
        </div>
        {c.unread > 0 && <span className="badge-red shrink-0">{t('chat.unreadN', { n: c.unread })}</span>}
      </div>
      {c.description && <p className="mt-2 line-clamp-2 text-sm text-slate-600">{c.description}</p>}
      <div className="mt-4 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
        <Initials name={c.teacher?.name} />
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold text-slate-900">{c.teacher?.name}</p>
          <p className="truncate text-xs text-slate-500">{[c.teacher?.position, c.teacher?.institution].filter(Boolean).join(' · ') || t('cls.teacher')}</p>
        </div>
        <TeacherBadge teacher={c.teacher} small />
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        <span className="badge-amber"><Clock size={12} />{t('cls.waiting', { n: c.reviews.waiting })}</span>
        <span className="badge-green"><ClipboardCheck size={12} />{t('cls.reviewed', { n: c.reviews.reviewed })}</span>
      </div>
      <div className="mt-auto flex flex-wrap gap-2 pt-4">
        <button onClick={() => onMessage(c)} className="btn-primary btn-sm flex-1"><MessageSquare size={15} />{t('cls.message')}</button>
        <button onClick={() => onReviews(c)} className="btn-secondary btn-sm flex-1"><ClipboardCheck size={15} />{t('cls.reviews')}</button>
        <button onClick={() => onLeave(c)} className="btn-ghost btn-sm text-red-600" title={t('cls.leave')}><LogOut size={15} /></button>
      </div>
    </div>
  );
}

const STATUS_BADGE = { waiting: 'badge-amber', reviewed: 'badge-green', withdrawn: 'badge-gray' };

/** The teacher's review of a shared assessment, as the learner sees it. */
export function ReviewView({ id, onClose, onChanged }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  useEffect(() => { if (id) { setData(null); fetchReview(id).then((r) => setData(r.data)).catch(() => setData(false)); } }, [id]);
  const rr = data?.request;
  const fb = rr?.feedback || {};
  const withdraw = async () => {
    if (!window.confirm(t('cls.confirmWithdraw'))) return;
    await withdrawReview(id).catch(() => {});
    onChanged?.(); onClose();
  };
  const reviewedParts = (data?.report?.parts || []).filter((p) => p.review);
  return (
    <Dialog open={Boolean(id)} onClose={onClose} width="max-w-2xl" icon={ClipboardCheck}
      title={t('cls.reviewTitle')} subtitle={rr ? `${data.class_name} · ${t('cls.assessmentOf', { date: rr.summary?.date })}` : ''}>
      {data === null ? <div className="grid place-items-center py-10"><Loader2 className="animate-spin text-slate-400" /></div>
        : data === false ? <p className="text-slate-600">{t('chat.failed')}</p> : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-3">
            <Initials name={data.teacher?.name} />
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-slate-900">{data.teacher?.name}</p>
              <p className="text-xs text-slate-500">{data.teacher?.institution}</p>
            </div>
            <span className={STATUS_BADGE[rr.status]}>{t(`cls.st.${rr.status}`)}</span>
          </div>
          {rr.note && <p className="rounded-xl bg-slate-50 p-3 text-sm text-slate-600"><span className="font-semibold">{t('cls.yourNote')}:</span> {rr.note}</p>}
          {rr.status === 'waiting' && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              {t('cls.waitingText', { date: fmtDate(rr.created_at) })}
              <button onClick={withdraw} className="mt-3 flex items-center gap-1.5 font-semibold text-amber-900 underline"><Undo2 size={14} />{t('cls.withdraw')}</button>
            </div>
          )}
          {rr.status === 'reviewed' && (
            <>
              <div className="rounded-xl border border-emerald-200 bg-white p-4">
                <p className="flex items-center gap-2 text-sm font-bold text-emerald-800"><Sparkles size={16} />{t('cls.overall')} · {fmtDate(rr.reviewed_at)}</p>
                <p className="mt-2 whitespace-pre-wrap leading-relaxed text-slate-800">{fb.overall}</p>
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {[['strengths', ThumbsUp, 'text-emerald-600'], ['improve', Target, 'text-amber-600'], ['practice', Dumbbell, 'text-brand-600']].map(([k, Icon, c]) => fb[k] && (
                  <div key={k} className="rounded-xl border border-slate-200 p-3">
                    <p className={`flex items-center gap-1.5 text-sm font-semibold ${c}`}><Icon size={15} />{t(`cls.fb.${k}`)}</p>
                    <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">{fb[k]}</p>
                  </div>
                ))}
              </div>
              {reviewedParts.length > 0 && (
                <div>
                  <h4 className="mb-2 font-semibold text-slate-900">{t('cls.perAnswer')}</h4>
                  <ul className="space-y-2">
                    {reviewedParts.map((p) => (
                      <li key={p.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-slate-800">{t('cls.part', { n: String(p.part).replace('part_', '') })}</span>
                          <span className="text-slate-600">
                            {p.review.score !== p.review.ai_score
                              ? <>{t('cls.aiScore')} <s>{p.review.ai_score}</s> → <strong className="text-emerald-700">{p.review.score}</strong></>
                              : <>{t('cls.confirmed', { score: p.review.score })}</>}
                          </span>
                        </div>
                        {p.review.note && <p className="mt-1.5 whitespace-pre-wrap text-slate-700">“{p.review.note}”</p>}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
          <Link to={`/report/${rr.session_id}`} className="btn-secondary w-full"><FileText size={16} />{t('cls.openReport')}<ArrowRight size={15} /></Link>
        </div>
      )}
    </Dialog>
  );
}

function ReviewList({ classCode, onOpen, refresh }) {
  const { t } = useI18n();
  const [rows, setRows] = useState(null);
  useEffect(() => { fetchReviews(classCode ? { class_code: classCode } : {}).then((r) => setRows(r.data.requests)).catch(() => setRows([])); }, [classCode, refresh]);
  if (rows === null) return <div className="space-y-2">{[0, 1].map((i) => <div key={i} className="skeleton h-16" />)}</div>;
  if (!rows.length) return (
    <div className="card card-pad text-center text-slate-500">
      <ClipboardCheck size={32} className="mx-auto mb-2 text-slate-300" />
      <p className="font-medium text-slate-700">{t('cls.noReviews')}</p>
      <p className="mt-1 text-sm">{t('cls.noReviewsText')}</p>
      <Link to="/speaking-room" className="btn-primary btn-sm mt-4">{t('dash.start')}</Link>
    </div>
  );
  return (
    <ul className="space-y-2">
      {rows.map((r) => (
        <li key={r.id}>
          <button onClick={() => onOpen(r.id)} className="card flex w-full flex-wrap items-center gap-3 p-4 text-left transition hover:shadow-lift">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-50 text-brand-600"><FileText size={19} /></span>
            <span className="min-w-0 flex-1">
              <span className="block font-semibold text-slate-900">{t('cls.assessmentOf', { date: r.summary?.date })} · CEFR {r.summary?.level}</span>
              <span className="block truncate text-sm text-slate-500">{r.class_name} · {r.teacher?.name}{r.feedback?.overall ? ` · “${r.feedback.overall.slice(0, 80)}”` : ''}</span>
            </span>
            <span className={STATUS_BADGE[r.status]}>{t(`cls.st.${r.status}`)}</span>
          </button>
        </li>
      ))}
    </ul>
  );
}

/** My classes: every learner type (school, university, working professional) can join a teacher's class, message
 *  the teacher and see the reviews of the assessments they shared. */
export default function MyClasses() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const [classes, setClasses] = useState(null);
  // the tab is part of the address (?tab=), so the menu and the back button lead to the right one
  const tab = ['classes', 'messages', 'reviews'].includes(params.get('tab')) ? params.get('tab')
    : params.get('thread') !== null ? 'messages' : params.get('review') ? 'reviews' : 'classes';
  const [filter, setFilter] = useState('');
  const [join, setJoin] = useState(params.get('join') !== null);
  const [review, setReview] = useState(params.get('review'));
  const [refresh, setRefresh] = useState(0);
  const [leaving, setLeaving] = useState(null);
  const [finding, setFinding] = useState(false);

  const load = useCallback(() => fetchMyClasses().then((r) => setClasses(r.data.classes)).catch(() => setClasses([])), []);
  useEffect(() => { load(); }, [load, refresh]);

  const go = (next, code = '') => { setFilter(code); setParams(next === 'classes' ? {} : { tab: next }); };
  const doLeave = async () => {
    await leaveClass(leaving.class_code).catch(() => {});
    setLeaving(null); setRefresh((x) => x + 1);
  };
  const unread = (classes || []).reduce((n, c) => n + c.unread, 0);
  const TABS = [['classes', GraduationCap, classes?.length], ['messages', MessageSquare, unread || null], ['reviews', ClipboardCheck, null]];

  return (
    <AppShell>
      <PageHeader image={BANNERS.teacher} title={t('cls.title')} subtitle={t('cls.subtitle')}
        actions={<div className="flex flex-wrap gap-2"><button onClick={() => setJoin(true)} className="btn-primary"><Plus size={17} />{t('dash.joinClass')}</button>
          <button onClick={() => setFinding(true)} className="btn-secondary"><UserPlus size={17} />{t('jr.askTeacher')}</button></div>} />

      <div className="tabbar mb-6 items-center" role="tablist">
        {TABS.map(([k, Icon, n]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => go(k)}
            className={`tab ${tab === k ? 'tab-active' : ''}`}>
            <Icon size={16} />{t(`cls.tab.${k}`)}{n ? <span className={k === 'messages' ? 'tab-count-alert' : 'tab-count'}>{n}</span> : null}
          </button>
        ))}
        {filter && <button onClick={() => setFilter('')} className="badge-brand ml-1">{filter} ✕</button>}
      </div>

      {tab === 'classes' && <MyJoinRequests refresh={refresh} onChanged={() => setRefresh((x) => x + 1)} />}
      {tab === 'classes' && (classes === null ? (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <div key={i} className="card h-64 animate-pulse bg-slate-100" />)}</div>
      ) : classes.length === 0 ? (
        <div className="card card-pad mx-auto max-w-2xl text-center">
          <span className="mx-auto grid h-16 w-16 place-items-center rounded-xl bg-brand-50 text-brand-600"><Users size={30} /></span>
          <h2 className="mt-4 text-2xl font-bold text-slate-900">{t('cls.emptyTitle')}</h2>
          <p className="mt-2 text-slate-600">{t('cls.emptyText')}</p>
          <div className="mt-6 flex flex-wrap justify-center gap-2"><button onClick={() => setJoin(true)} className="btn-primary"><KeyRound size={17} />{t('dash.joinClass')}</button>
            <button onClick={() => setFinding(true)} className="btn-secondary"><UserPlus size={17} />{t('jr.askTeacher')}</button></div>
          <p className="mt-3 text-xs text-slate-500">{t('jr.noCode')}</p>
          <p className="mt-5 flex items-start justify-center gap-2 text-left text-xs text-slate-500"><ShieldCheck size={15} className="mt-0.5 shrink-0" />{t('cls.joinPrivacy')}</p>
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
          {classes.map((c) => (
            <ClassCard key={c.class_code} c={c} onMessage={(x) => go('messages', x.class_code)}
              onReviews={(x) => go('reviews', x.class_code)} onLeave={setLeaving} />
          ))}
        </div>
      ))}

      {tab === 'messages' && (
        <Conversations side="learner" classCode={filter} classes={classes || []} initialThread={params.get('thread') || null} height="h-[min(42rem,calc(100dvh-12rem))]"
          onUnread={() => window.dispatchEvent(new Event('linguify:messages-read'))} />
      )}

      {tab === 'reviews' && <ReviewList classCode={filter} onOpen={setReview} refresh={refresh} />}

      <FindTeacherDialog open={finding} onClose={() => { setFinding(false); setRefresh((x) => x + 1); }} onChanged={() => setRefresh((x) => x + 1)} />
      <JoinClassDialog open={join} onClose={() => setJoin(false)} initialCode={params.get('join') || ''} onJoined={() => setRefresh((x) => x + 1)} />
      <ReviewView id={review} onClose={() => { setReview(null); setParams(tab === 'classes' ? {} : { tab }, { replace: true }); }} onChanged={() => setRefresh((x) => x + 1)} />
      <Dialog open={Boolean(leaving)} onClose={() => setLeaving(null)} title={t('cls.leaveTitle', { name: leaving?.class_name })} icon={LogOut} width="max-w-md"
        footer={<div className="flex justify-end gap-2"><button onClick={() => setLeaving(null)} className="btn-secondary">{t('common.cancel')}</button><button onClick={doLeave} className="btn-danger">{t('cls.leave')}</button></div>}>
        <p className="text-slate-600">{t('cls.leaveText')}</p>
      </Dialog>
    </AppShell>
  );
}
