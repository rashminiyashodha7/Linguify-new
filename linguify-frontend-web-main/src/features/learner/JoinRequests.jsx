import React, { useCallback, useEffect, useState } from 'react';
import { Search, Send, Loader2, CheckCircle2, X, Check, UserPlus, Clock, Hourglass, BadgeCheck } from 'lucide-react';
import Dialog from '../../components/Dialog';
import { Initials } from '../../components/chat/Conversations';
import { findTeacher, requestToJoin, fetchJoinRequests, cancelJoinRequest, decideJoinRequest } from '../../api/portal';
import { useI18n } from '../../i18n';

const errText = (err, fallback) => err?.response?.data?.error || fallback;

/** Learner: find a teacher they know by exact e-mail or @username and ask to join one of the teacher's classes. */
export function FindTeacherDialog({ open, onClose, onChanged }) {
  const { t } = useI18n();
  const [q, setQ] = useState('');
  const [found, setFound] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [note, setNote] = useState('');
  const [sending, setSending] = useState(null);

  useEffect(() => { if (open) { setQ(''); setFound(null); setError(''); setNote(''); } }, [open]);

  const search = async (e) => {
    e?.preventDefault();
    setBusy(true); setError(''); setFound(null);
    try { setFound((await findTeacher(q.trim())).data); } catch (err) { setError(errText(err, t('chat.failed'))); }
    setBusy(false);
  };
  const ask = async (cls) => {
    setSending(cls.id); setError('');
    try {
      await requestToJoin(cls.id, note.trim());
      setFound((f) => ({ ...f, classes: f.classes.map((c) => (c.id === cls.id ? { ...c, request: { status: 'pending' } } : c)) }));
      onChanged?.();
    } catch (err) { setError(errText(err, t('chat.failed'))); }
    setSending(null);
  };

  return (
    <Dialog open={open} onClose={onClose} title={t('jr.findTitle')} subtitle={t('jr.findText')} icon={UserPlus} width="max-w-lg">
      <form onSubmit={search} className="flex gap-2">
        <label className="sr-only" htmlFor="jr-q">{t('jr.findLabel')}</label>
        <input id="jr-q" autoFocus value={q} onChange={(e) => setQ(e.target.value)} className="input flex-1"
          placeholder={t('jr.findPlaceholder')} autoComplete="off" />
        <button disabled={busy || q.trim().length < 3} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Search size={16} />}{t('jr.search')}</button>
      </form>
      {error && <p className="mt-3 rounded-lg bg-red-50 p-2.5 text-sm text-red-700" role="alert">{error}</p>}
      {found && (
        <div className="mt-4 space-y-3">
          <div className="flex items-center gap-3 rounded-xl bg-slate-50 p-3">
            <Initials name={found.teacher?.name} />
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold text-slate-900">{found.teacher?.name}</p>
              <p className="truncate text-xs text-slate-500">{[found.teacher?.position, found.teacher?.institution].filter(Boolean).join(' · ') || t('cls.teacher')}</p>
            </div>
            {found.teacher?.verified ? <span className="badge-green !text-[11px]"><BadgeCheck size={13} />{t('cls.verified')}</span>
              : <span className="badge-gray !text-[11px]">{t('cls.notVerified')}</span>}
          </div>
          {found.classes.length === 0 ? <p className="text-sm text-slate-600">{t('jr.noClasses')}</p> : (
            <>
              <label className="label" htmlFor="jr-note">{t('jr.noteLabel')}</label>
              <textarea id="jr-note" rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)}
                className="input" placeholder={t('jr.notePlaceholder')} />
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {found.classes.map((c) => (
                  <li key={c.id} className="flex items-center justify-between gap-3 p-3">
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-slate-900">{c.class_name}</p>
                      {c.description && <p className="line-clamp-1 text-xs text-slate-500">{c.description}</p>}
                    </div>
                    {c.member ? <span className="badge-green shrink-0"><CheckCircle2 size={13} />{t('jr.member')}</span>
                      : c.request?.status === 'pending' ? <span className="badge-amber shrink-0"><Hourglass size={13} />{t('jr.st.pending')}</span>
                      : <button onClick={() => ask(c)} disabled={sending === c.id} className="btn-primary btn-sm shrink-0">
                          {sending === c.id ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}{t('jr.ask')}</button>}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      <p className="mt-4 text-xs leading-relaxed text-slate-500">{t('jr.privacy')}</p>
    </Dialog>
  );
}

const ST_BADGE = { pending: 'badge-amber', approved: 'badge-green', declined: 'badge-red', cancelled: 'badge-gray' };

/** Learner: their requests that are open or were answered in the last 30 days. */
export function MyJoinRequests({ refresh, onChanged }) {
  const { t } = useI18n();
  const [rows, setRows] = useState([]);
  const load = useCallback(() => fetchJoinRequests().then((r) => setRows(r.data.requests || [])).catch(() => setRows([])), []);
  useEffect(() => { load(); }, [load, refresh]);
  const month = Date.now() - 30 * 864e5;
  const shown = rows.filter((r) => r.status === 'pending' || (r.status !== 'cancelled' && new Date(r.decided_at || r.created_at).getTime() > month));
  if (!shown.length) return null;
  const cancel = async (r) => { await cancelJoinRequest(r.id).catch(() => {}); load(); onChanged?.(); };
  return (
    <div className="card card-pad mb-6">
      <h2 className="mb-3 text-sm font-semibold text-slate-900">{t('jr.mine')}</h2>
      <ul className="divide-y divide-slate-100">
        {shown.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-900">{r.class?.class_name}</p>
              <p className="truncate text-xs text-slate-500">{r.teacher?.name}{r.teacher?.institution ? ` · ${r.teacher.institution}` : ''}</p>
            </div>
            <div className="flex items-center gap-2">
              <span className={ST_BADGE[r.status]}>{t(`jr.st.${r.status}`)}</span>
              {r.status === 'pending' && <button onClick={() => cancel(r)} className="btn-ghost btn-sm">{t('common.cancel')}</button>}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Teacher: open requests to join their classes, with approve / decline. */
export function TeacherJoinRequests({ onDecided }) {
  const { t } = useI18n();
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(() => fetchJoinRequests().then((r) => setRows(r.data.requests || [])).catch(() => setRows([])), []);
  useEffect(() => {
    load();
    const onFocus = () => load();
    window.addEventListener('focus', onFocus);
    return () => window.removeEventListener('focus', onFocus);
  }, [load]);
  if (!rows.length) return null;
  const decide = async (r, decision) => {
    setBusy(r.id); setError('');
    try { await decideJoinRequest(r.id, decision); onDecided?.(r, decision); } catch (err) { setError(errText(err, t('chat.failed'))); }
    setBusy(null); load();
  };
  return (
    <div className="card mb-6 border-amber-200 p-5" id="join-requests">
      <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900"><Clock size={16} className="text-amber-600" />{t('jr.incoming', { n: rows.length })}</h2>
      <p className="mt-1 text-xs text-slate-500">{t('jr.incomingText')}</p>
      {error && <p className="mt-3 rounded-lg bg-red-50 p-2.5 text-sm text-red-700" role="alert">{error}</p>}
      <ul className="mt-3 divide-y divide-slate-100">
        {rows.map((r) => (
          <li key={r.id} className="flex flex-col gap-3 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-center gap-3">
              <Initials name={r.learner?.name} />
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-slate-900">{r.learner?.name}
                  <span className="ml-2 font-normal text-slate-500">{r.learner?.username ? `@${r.learner.username}` : r.learner?.email}</span></p>
                <p className="truncate text-xs text-slate-500">{t('jr.wantsToJoin', { name: r.class?.class_name })} · {r.learner?.role}</p>
                {r.message && <p className="mt-1 text-xs italic text-slate-600">“{r.message}”</p>}
              </div>
            </div>
            <div className="flex shrink-0 gap-2">
              <button onClick={() => decide(r, 'approve')} disabled={busy === r.id} className="btn-primary btn-sm"><Check size={15} />{t('jr.approve')}</button>
              <button onClick={() => decide(r, 'decline')} disabled={busy === r.id} className="btn-secondary btn-sm"><X size={15} />{t('jr.decline')}</button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
