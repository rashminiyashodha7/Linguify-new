import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  MessageSquare, Send, Trash2, ArrowLeft, Plus, Search, BadgeCheck, ClipboardCheck, FileText, Loader2, Archive,
  CheckCheck, Check, MoreVertical, Flag, ChevronRight,
} from 'lucide-react';
import {
  fetchThreads, fetchThread, sendMessage, deleteMessage, hideThread, startThread, reportMessage,
} from '../../api/portal';
import { useI18n } from '../../i18n';
import Dialog from '../Dialog';
import { timeAgo } from '../engage/NotificationBell';

const OPEN_POLL_MS = 5000;   // the open conversation
const LIST_POLL_MS = 20000;  // the list

export function Initials({ name, className = 'h-10 w-10 text-sm' }) {
  const text = (name || '?').replace('@', '').split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join('');
  return <span className={`grid shrink-0 place-items-center rounded-full bg-brand-gradient font-bold text-white ${className}`} aria-hidden="true">{text || '?'}</span>;
}

function when(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  const today = new Date();
  return d.toDateString() === today.toDateString()
    ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString([], { day: 'numeric', month: 'short' }) + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function WithLine({ who, teacherView }) {
  const { t } = useI18n();
  if (!who) return null;
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <span className="truncate font-semibold text-slate-900">{who.name}</span>
      {!teacherView && who.verified && <BadgeCheck size={15} className="shrink-0 text-emerald-600" aria-label={t('chat.verifiedTeacher')} />}
      {teacherView && who.username && <span className="truncate text-xs text-slate-400">@{who.username}</span>}
    </span>
  );
}

/** Start a conversation. A learner picks one of their classes; a teacher picks a class and one of its learners. */
export function NewConversation({ open, onClose, onStarted, classes = [], students = null, presetClass = '', presetStudent = '' }) {
  const { t } = useI18n();
  const [form, setForm] = useState({ class_code: presetClass || classes[0]?.class_code || '', student_id: '', subject: '', body: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (open) setForm((f) => ({ ...f, class_code: presetClass || f.class_code || classes[0]?.class_code || '', student_id: presetStudent ? String(presetStudent) : f.student_id }));
  }, [open, presetClass, presetStudent, classes]);
  const roster = students ? (students[form.class_code] || []) : null;
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      const r = await startThread(form);
      onStarted?.(r.data.thread.id);
      setForm((f) => ({ ...f, subject: '', body: '', student_id: '' }));
      onClose();
    } catch (err) {
      setError(err.response?.data?.error || t('chat.failed'));
    }
    setBusy(false);
  };
  return (
    <Dialog open={open} onClose={onClose} title={t('chat.new')} icon={MessageSquare} subtitle={t('chat.newText')}>
      {classes.length === 0 ? <p className="text-slate-600">{t('chat.noClasses')}</p> : (
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label" htmlFor="nc-class">{t('chat.class')}</label>
            <select id="nc-class" className="input" value={form.class_code} onChange={(e) => setForm({ ...form, class_code: e.target.value, student_id: '' })}>
              {classes.map((c) => <option key={c.class_code} value={c.class_code}>{c.class_name} ({c.class_code}){c.teacher ? ` · ${c.teacher.name}` : ''}</option>)}
            </select>
          </div>
          {roster && (
            <div>
              <label className="label" htmlFor="nc-student">{t('chat.learner')}</label>
              <select id="nc-student" required className="input" value={form.student_id} onChange={(e) => setForm({ ...form, student_id: e.target.value })}>
                <option value="">{t('chat.chooseLearner')}</option>
                {roster.map((s) => <option key={s.id} value={s.id}>{s.full_name}{s.username ? ` (@${s.username})` : ''} · {s.email}</option>)}
              </select>
            </div>
          )}
          <div>
            <label className="label" htmlFor="nc-subject">{t('contact.subject')}</label>
            <input id="nc-subject" className="input" maxLength={200} value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} placeholder={t('contact.subjectHint')} />
          </div>
          <div>
            <label className="label" htmlFor="nc-body">{t('contact.message')}</label>
            <textarea id="nc-body" required rows={5} maxLength={4000} className="input resize-y" value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
          </div>
          {error && <p className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="btn-secondary">{t('common.cancel')}</button>
            <button disabled={busy || !form.body.trim() || (roster && !form.student_id)} className="btn-primary">
              {busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}{t('common.send')}
            </button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

const REPORT_REASONS = ['harassment', 'inappropriate', 'spam', 'safety', 'other'];

/** A participant reports the other person's message. Only that one message becomes visible to an administrator. */
function ReportDialog({ threadId, message, onClose }) {
  const { t } = useI18n();
  const [reason, setReason] = useState('inappropriate');
  const [detail, setDetail] = useState('');
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState('');
  const [error, setError] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      const r = await reportMessage(threadId, message.id, { reason, detail });
      setDone(r.data?.message || t('site.reportThanks'));
    } catch (err) { setError(err.response?.data?.error || t('chat.failed')); }
    setBusy(false);
  };
  return (
    <Dialog open={!!message} onClose={onClose} title={t('site.reportTitle')} icon={Flag}>
      {done ? (
        <div className="space-y-4">
          <p className="text-sm text-slate-700">{done}</p>
          <div className="flex justify-end"><button type="button" onClick={onClose} className="btn-primary">{t('common.close')}</button></div>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          <p className="text-sm text-slate-600">{t('site.reportText')}</p>
          <blockquote className="max-h-28 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">{message?.body}</blockquote>
          <div>
            <label className="label" htmlFor="report-reason">{t('site.reportReason')}</label>
            <select id="report-reason" className="input" value={reason} onChange={(e) => setReason(e.target.value)}>
              {REPORT_REASONS.map((r) => <option key={r} value={r}>{t(`site.reason.${r}`)}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="report-detail">{t('site.reportDetail')}</label>
            <textarea id="report-detail" rows={3} maxLength={1000} className="input resize-y" value={detail} onChange={(e) => setDetail(e.target.value)} />
          </div>
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-3">
            <button type="button" onClick={onClose} className="btn-secondary">{t('common.cancel')}</button>
            <button disabled={busy} className="btn-primary">{busy ? <Loader2 size={15} className="animate-spin" /> : <Flag size={15} />}{t('site.reportSend')}</button>
          </div>
        </form>
      )}
    </Dialog>
  );
}

/** A review request or a finished review: a structured card rather than a coloured bubble. */
function ReviewCard({ m, side }) {
  const { t } = useI18n();
  const done = m.kind === 'review';
  const Icon = done ? ClipboardCheck : FileText;
  return (
    <div className={`overflow-hidden rounded-xl border border-slate-200 bg-white shadow-card border-l-4 ${done ? '!border-l-emerald-600' : '!border-l-brand-600'}`}>
      <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
        <Icon size={14} className={done ? 'text-emerald-600' : 'text-brand-600'} />
        {t(done ? 'chat.reviewDone' : 'chat.reviewAsked')}
      </div>
      <div className="whitespace-pre-wrap break-words px-4 py-3 text-[15px] leading-relaxed text-slate-800">{m.body}</div>
      {m.ref && (
        <Link to={side === 'teacher' ? `/portal?tab=reviews&request=${m.ref}` : `/classes?review=${m.ref}`}
          className="flex items-center justify-between gap-2 border-t border-slate-100 px-4 py-2.5 text-sm font-semibold text-brand-700 hover:bg-slate-50">
          {t(side === 'teacher' && m.kind === 'review_request' ? 'chat.openToReview' : 'chat.openReport')}
          <ChevronRight size={16} />
        </Link>
      )}
    </div>
  );
}

function Bubble({ m, onDelete, onReport, side }) {
  const { t } = useI18n();
  const [menu, setMenu] = useState(false);
  const special = (m.kind === 'review_request' || m.kind === 'review') && !m.deleted;
  return (
    <div className={`group flex ${m.mine ? 'justify-end' : 'justify-start'}`}>
      <div className={`relative ${special ? 'w-full max-w-md' : 'max-w-[85%] sm:max-w-[75%]'}`}>
        {special ? <ReviewCard m={m} side={side} /> : (
          <div className={`whitespace-pre-wrap break-words rounded-xl px-4 py-2.5 text-[15px] leading-relaxed ${
            m.deleted ? 'border border-dashed border-slate-300 bg-white italic text-slate-500'
              : m.mine ? 'rounded-br-md bg-brand-600 text-white' : 'rounded-bl-md border border-slate-200 bg-white text-slate-800'}`}>
            {m.deleted ? t('chat.deleted') : m.body}
          </div>
        )}
        <div className={`mt-0.5 flex items-center gap-1 text-[11px] text-slate-400 ${m.mine ? 'justify-end' : ''}`}>{when(m.created_at)}</div>
        {m.mine && !m.deleted && (
          <div className="absolute -left-9 top-1">
            <button type="button" onClick={() => setMenu((x) => !x)} aria-label={t('chat.options')}
              className="grid h-7 w-7 place-items-center rounded-full text-slate-400 opacity-0 transition hover:bg-slate-100 focus:opacity-100 group-hover:opacity-100">
              <MoreVertical size={15} />
            </button>
            {menu && (
              <div className="absolute left-0 top-8 z-10 w-44 rounded-xl border border-slate-200 bg-white p-1 shadow-xl" onMouseLeave={() => setMenu(false)}>
                <button type="button" onClick={() => { navigator.clipboard?.writeText(m.body); setMenu(false); }} className="w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-slate-50">{t('chat.copy')}</button>
                <button type="button" onClick={() => { setMenu(false); onDelete(m); }} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm text-red-600 hover:bg-red-50"><Trash2 size={14} />{t('chat.deleteForEveryone')}</button>
              </div>
            )}
          </div>
        )}
        {!m.mine && !m.deleted && onReport && (
          <div className="absolute -right-9 top-1">
            <button type="button" onClick={() => onReport(m)} aria-label={t('site.reportTitle')} title={t('site.reportTitle')}
              className="grid h-7 w-7 place-items-center rounded-full text-slate-400 opacity-0 transition hover:bg-slate-100 hover:text-slate-700 focus:opacity-100 group-hover:opacity-100">
              <Flag size={14} />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function ConversationPane({ id, side, onBack, onChanged }) {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reporting, setReporting] = useState(null);
  const end = useRef(null);
  const box = useRef(null);
  const count = useRef(0);

  const load = useCallback(() => fetchThread(id).then((r) => {
    setData(r.data);
    if (r.data.messages.length !== count.current) {
      count.current = r.data.messages.length;
      setTimeout(() => end.current?.scrollIntoView({ block: 'end' }), 30);
      onChanged?.();
    }
  }).catch((e) => setError(e.response?.data?.error || t('chat.failed'))), [id]);

  useEffect(() => {
    count.current = 0; setData(null); setDraft(''); setError('');
    load();
    const timer = setInterval(() => document.visibilityState === 'visible' && load(), OPEN_POLL_MS);
    const onNew = () => load();
    window.addEventListener('linguify:new-notices', onNew);
    return () => { clearInterval(timer); window.removeEventListener('linguify:new-notices', onNew); };
  }, [id, load]);

  const send = async (e) => {
    e?.preventDefault();
    const body = draft.trim();
    if (!body || busy) return;
    setBusy(true); setError('');
    try {
      await sendMessage(id, body);
      setDraft('');
      await load();
      box.current?.focus();
    } catch (err) {
      setError(err.response?.data?.error || t('chat.failed'));
    }
    setBusy(false);
  };
  const remove = async (m) => {
    if (!window.confirm(t('chat.confirmDelete'))) return;
    await deleteMessage(id, m.id).catch(() => {});
    load();
  };
  const hide = async () => {
    if (!window.confirm(t('chat.confirmHide'))) return;
    await hideThread(id).catch(() => {});
    onChanged?.(); onBack?.(true);
  };

  if (!data) return <div className="grid h-full place-items-center p-10 text-slate-400"><Loader2 className="animate-spin" /></div>;
  const th = data.thread;
  const last = data.messages[data.messages.length - 1];
  const seen = last?.mine && data.seen_until && new Date(data.seen_until) >= new Date(last.created_at);
  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center gap-3 border-b border-slate-100 px-4 py-3">
        <button type="button" onClick={() => onBack?.()} className="btn-ghost !p-2 lg:hidden" aria-label={t('common.back')}><ArrowLeft size={18} /></button>
        <Initials name={th.with?.name} />
        <div className="min-w-0 flex-1">
          <WithLine who={th.with} teacherView={side === 'teacher'} />
          <p className="truncate text-xs text-slate-500">
            {side === 'teacher' ? th.with?.email : [th.with?.position, th.with?.institution].filter(Boolean).join(' · ')}
            {' · '}{th.class_name} · {th.subject}
          </p>
        </div>
        <button type="button" onClick={hide} className="btn-ghost !p-2" title={t('chat.hide')} aria-label={t('chat.hide')}><Archive size={17} /></button>
      </div>
      <div className="min-h-0 flex-1 space-y-3 overflow-y-auto bg-slate-50 px-4 py-4 sm:px-10" aria-live="polite">
        {data.messages.map((m) => <Bubble key={m.id} m={m} side={side} onDelete={remove} onReport={setReporting} />)}
        {last?.mine && (
          <p className="flex items-center justify-end gap-1 text-[11px] text-slate-400">
            {seen ? <><CheckCheck size={13} className="text-brand-600" />{t('chat.seen')}</> : <><Check size={13} />{t('chat.sent')}</>}
          </p>
        )}
        <div ref={end} />
      </div>
      <form onSubmit={send} className="border-t border-slate-100 bg-white p-3">
        {error && <p role="alert" className="mb-2 rounded-lg border border-red-200 bg-red-50 p-2 text-sm text-red-700">{error}</p>}
        <div className="flex items-end gap-2">
          <textarea ref={box} rows={1} value={draft} maxLength={4000} onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder={t('chat.write')} aria-label={t('chat.write')}
            className="input max-h-40 min-h-[2.75rem] flex-1 resize-none !py-2.5" style={{ fieldSizing: 'content' }} />
          <button disabled={busy || !draft.trim()} className="btn-primary h-11 !px-4" aria-label={t('common.send')}>
            {busy ? <Loader2 size={17} className="animate-spin" /> : <Send size={17} />}
          </button>
        </div>
        <p className="mt-1.5 text-[11px] text-slate-400">{t('chat.hint')} {t('site.chatPrivacy')}</p>
      </form>
      {reporting && <ReportDialog threadId={id} message={reporting} onClose={() => setReporting(null)} />}
    </div>
  );
}

/** Messages between learners and teachers: the conversation list and the open conversation side by side
 *  (one at a time on small screens). side: 'learner' | 'teacher'. */
export default function Conversations({ side, classCode, classes = [], students = null, initialThread, height = 'h-[36rem]', onUnread }) {
  const { t } = useI18n();
  const [list, setList] = useState(null);
  // initialThread: a thread id, or {classCode, learnerId} from a teacher's student row (opens their conversation,
  // or starts one with that learner already chosen)
  const wanted = initialThread && typeof initialThread === 'object' ? initialThread : null;
  const [active, setActive] = useState(wanted ? null : initialThread || null);
  const [q, setQ] = useState('');
  const [compose, setCompose] = useState(false);
  const [preset, setPreset] = useState({ cls: classCode || '', student: '' });

  const load = useCallback(() => fetchThreads(classCode).then((r) => {
    setList(r.data.threads);
    onUnread?.(r.data.threads.reduce((n, x) => n + x.unread, 0));
  }).catch(() => setList([])), [classCode]);
  useEffect(() => {
    load();
    const id = setInterval(() => document.visibilityState === 'visible' && load(), LIST_POLL_MS);
    window.addEventListener('linguify:new-notices', load);
    return () => { clearInterval(id); window.removeEventListener('linguify:new-notices', load); };
  }, [load]);
  useEffect(() => { if (initialThread && !wanted) setActive(initialThread); }, [initialThread]);
  useEffect(() => {
    if (!wanted || list === null) return;
    const found = list.find((x) => x.class_code === wanted.classCode && String(x.with?.id) === String(wanted.learnerId));
    if (found) setActive(found.id);
    else { setPreset({ cls: wanted.classCode, student: wanted.learnerId }); setCompose(true); }
  }, [wanted?.classCode, wanted?.learnerId, list === null]);

  const shown = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return (list || []).filter((x) => !needle || [x.with?.name, x.with?.email, x.with?.username, x.subject, x.class_name]
      .some((v) => (v || '').toLowerCase().includes(needle)));
  }, [list, q]);

  return (
    <div className={`card overflow-hidden ${height}`}>
      <div className="grid h-full lg:grid-cols-[22rem_1fr]">
        <aside className={`flex min-h-0 flex-col border-slate-100 lg:border-r ${active ? 'hidden lg:flex' : 'flex'}`}>
          <div className="flex items-center gap-2 border-b border-slate-100 p-3">
            <div className="relative flex-1">
              <Search size={15} className="absolute left-3 top-3 text-slate-400" />
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t('chat.search')} aria-label={t('chat.search')} className="input !py-2 pl-9 text-sm" />
            </div>
            <button type="button" onClick={() => { setPreset({ cls: classCode || '', student: '' }); setCompose(true); }} className="btn-primary !px-3 !py-2" title={t('chat.new')} aria-label={t('chat.new')}><Plus size={17} /></button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            {list === null ? (
              <div className="space-y-2 p-3">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-16" />)}</div>
            ) : shown.length === 0 ? (
              <div className="px-6 py-12 text-center text-sm text-slate-500">
                <MessageSquare size={30} className="mx-auto mb-2 text-slate-300" />{t(list.length ? 'chat.noMatch' : 'chat.empty')}
              </div>
            ) : (
              <ul className="divide-y divide-slate-100">
                {shown.map((x) => (
                  <li key={x.id}>
                    <button type="button" onClick={() => setActive(x.id)}
                      className={`flex w-full gap-3 border-l-2 px-3 py-3 text-left transition-colors hover:bg-slate-50 ${active === x.id ? 'border-brand-600 bg-slate-50' : 'border-transparent'}`}>
                      <Initials name={x.with?.name} />
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center justify-between gap-2">
                          <WithLine who={x.with} teacherView={side === 'teacher'} />
                          <span className="shrink-0 text-[11px] text-slate-400">{timeAgo(x.updated_at, t)}</span>
                        </span>
                        <span className="block truncate text-xs text-slate-500">{x.class_name} · {x.subject}</span>
                        <span className="mt-0.5 flex items-center justify-between gap-2">
                          <span className={`truncate text-[13px] ${x.unread ? 'font-semibold text-slate-900' : 'text-slate-500'}`}>
                            {x.last?.mine && `${t('chat.you')}: `}{x.last?.deleted ? t('chat.deleted') : x.last?.body}
                          </span>
                          {x.unread > 0 && <span className="grid h-5 min-w-[1.25rem] shrink-0 place-items-center rounded-full bg-brand-600 px-1 text-[11px] font-bold text-white">{x.unread}</span>}
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
        <section className={`min-h-0 ${active ? 'flex flex-col' : 'hidden lg:flex lg:flex-col'}`}>
          {active ? (
            <ConversationPane id={active} side={side} onChanged={load} onBack={(gone) => { setActive(null); if (gone) load(); }} />
          ) : (
            <div className="grid h-full place-items-center p-10 text-center text-slate-400">
              <div><MessageSquare size={40} className="mx-auto mb-3 text-slate-300" /><p>{t('chat.pick')}</p></div>
            </div>
          )}
        </section>
      </div>
      <NewConversation open={compose} onClose={() => setCompose(false)} classes={classes} students={students}
        presetClass={preset.cls} presetStudent={preset.student} onStarted={(id) => { load(); setActive(id); }} />
    </div>
  );
}
