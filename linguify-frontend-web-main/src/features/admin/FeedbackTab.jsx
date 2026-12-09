import React, { useCallback, useEffect, useState } from 'react';
import { Star, MessageSquareHeart, TrendingUp, Inbox, Check, Mail, Reply, Send, Loader2 } from 'lucide-react';
import { fetchAdminFeedback, setFeedbackStatus } from '../../api/engagement';
import { fetchContactMessages, setContactStatus, replyContact } from '../../api/admin';
import { Panel, Stat, Segmented, Empty, Loading, Notice, useFormat } from './ui';

function StarRow({ n, size = 15 }) {
  return (
    <span className="inline-flex" aria-label={`${n} / 5`}>
      {[1, 2, 3, 4, 5].map((i) => <Star key={i} size={size} className={i <= n ? 'fill-amber-400 text-amber-400' : 'text-slate-300'} />)}
    </span>
  );
}

const CONTACT_BADGE = { new: 'badge-amber', answered: 'badge-green', closed: 'badge-gray' };

/** The administrator's answer, e-mailed to the sender from Linguify's system mailbox. */
function ContactReply({ m, onSent }) {
  const { t } = useFormat();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const send = async () => {
    setBusy(true); setError('');
    try { const r = await replyContact(m.id, text); onSent(r.data.message); setOpen(false); setText(''); }
    catch (e) { setError(e.response?.data?.error || t('site.failed')); }
    setBusy(false);
  };
  if (!open) return <button onClick={() => setOpen(true)} className="btn-primary btn-sm"><Reply size={14} />{t(m.reply ? 'site.replyAgain' : 'site.replyEmail')}</button>;
  return (
    <div className="w-full space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
      <label className="label" htmlFor={`reply-${m.id}`}>{t('site.replyTo', { email: m.email })}</label>
      <textarea id={`reply-${m.id}`} rows={5} maxLength={4000} className="input resize-y bg-white" value={text} onChange={(e) => setText(e.target.value)} autoFocus />
      <p className="text-xs text-slate-500">{t('site.replyHint')}</p>
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-2 text-sm text-red-700">{error}</p>}
      <div className="flex justify-end gap-2">
        <button onClick={() => setOpen(false)} className="btn-secondary btn-sm">{t('common.cancel')}</button>
        <button onClick={send} disabled={busy || text.trim().length < 2} className="btn-primary btn-sm">{busy ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}{t('site.sendReply')}</button>
      </div>
    </div>
  );
}

/** Messages sent from the public Contact page; the administrator answers by e-mail and marks them. */
function ContactMessages() {
  const { t, dateTime } = useFormat();
  const [rows, setRows] = useState(null);
  const load = () => fetchContactMessages().then((r) => setRows(r.data.messages)).catch(() => setRows(false));
  useEffect(() => { load(); }, []);
  const mark = (m, status) => {
    setRows((x) => x.map((r) => (r.id === m.id ? { ...r, status } : r)));
    setContactStatus(m.id, status).catch(load);
  };
  if (rows === false) return <Notice tone="red">{t('admin.loadFailed')}</Notice>;
  if (!rows) return <Loading />;
  if (!rows.length) return <Panel><Empty>{t('site.noContact')}</Empty></Panel>;
  return (
    <Panel title={t('site.contactMessages')}>
      <ul className="divide-y divide-slate-100">
        {rows.map((m) => (
          <li key={m.id} className="py-4 first:pt-0 last:pb-0">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-semibold text-slate-900">{m.name}{m.organization && <span className="font-normal text-slate-500"> · {m.organization}</span>}</p>
                <p className="text-xs text-slate-500">{m.email} · {t(`site.topic.${m.topic}`)} · {dateTime(m.created_at)}</p>
              </div>
              <span className={CONTACT_BADGE[m.status] || 'badge-gray'}>{t(`site.cs.${m.status}`)}</span>
            </div>
            <p className="mt-2 whitespace-pre-line text-sm text-slate-800">{m.message}</p>
            {m.reply && (
              <div className="mt-3 rounded-lg border border-slate-200 border-l-4 border-l-emerald-600 bg-white p-3 text-sm">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{t('site.yourReply', { date: dateTime(m.replied_at) })}</p>
                <p className="mt-1 whitespace-pre-line text-slate-800">{m.reply}</p>
              </div>
            )}
            <div className="mt-3 flex flex-wrap gap-2">
              <ContactReply m={m} onSent={(next) => setRows((x) => x.map((r) => (r.id === next.id ? next : r)))} />
              {m.status !== 'answered' && <button onClick={() => mark(m, 'answered')} className="btn-secondary btn-sm"><Check size={14} />{t('site.markAnswered')}</button>}
              {m.status !== 'closed' && <button onClick={() => mark(m, 'closed')} className="btn-ghost btn-sm">{t('site.close')}</button>}
              {m.status !== 'new' && <button onClick={() => mark(m, 'new')} className="btn-ghost btn-sm">{t('ux.fbReopen')}</button>}
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export default function FeedbackTab({ onOpenUser, initialView }) {
  const { t } = useFormat();
  const [view, setView] = useState(initialView === 'contact' ? 'contact' : 'feedback');
  return (
    <div className="space-y-4">
      <div className="tabbar">
        <button onClick={() => setView('feedback')} className={`tab ${view === 'feedback' ? 'tab-active' : ''}`}><MessageSquareHeart size={16} />{t('ux.fbTab')}</button>
        <button onClick={() => setView('contact')} className={`tab ${view === 'contact' ? 'tab-active' : ''}`}><Mail size={16} />{t('site.contactMessages')}</button>
      </div>
      {view === 'feedback' ? <UserFeedback onOpenUser={onOpenUser} /> : <ContactMessages />}
    </div>
  );
}

/** What users say: average rating, the spread of stars, ratings by role and the comments, which an administrator
 *  marks as read or done. */
function UserFeedback({ onOpenUser }) {
  const { t, dateTime } = useFormat();
  const [status, setStatus] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  const load = useCallback(() => {
    setError(false);
    fetchAdminFeedback(status).then((r) => setData(r.data)).catch(() => setError(true));
  }, [status]);
  useEffect(() => { load(); }, [load]);

  const mark = (item, next) => {
    setData((d) => ({ ...d, items: d.items.map((x) => (x.id === item.id ? { ...x, status: next } : x)) }));
    setFeedbackStatus(item.id, next).catch(load);
  };

  if (error) return <Notice tone="red">{t('ux.fbAdminFailed')}</Notice>;
  if (!data) return <Loading />;
  const s = data.summary;
  const max = Math.max(1, ...Object.values(s.distribution || {}));
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={Star} tone="amber" label={t('ux.fbAvg')} value={s.average != null ? `${s.average} / 5` : null} hint={t('ux.fbCount', { n: s.count })} />
        <Stat icon={TrendingUp} tone="green" label={t('ux.fbAvg30')} value={s.average_30d != null ? `${s.average_30d} / 5` : null} hint={t('ux.fbCount', { n: s.count_30d })} />
        <Stat icon={Inbox} tone="brand" label={t('ux.fbNew')} value={s.new} />
        <Stat icon={MessageSquareHeart} tone="violet" label={t('ux.fbWithComment')} value={(data.items || []).filter((i) => i.comment).length} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title={t('ux.fbDistribution')}>
          <ul className="space-y-2">
            {[5, 4, 3, 2, 1].map((n) => (
              <li key={n} className="flex items-center gap-3 text-sm">
                <StarRow n={n} size={14} />
                <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-amber-400" style={{ width: `${(s.distribution[n] / max) * 100}%` }} /></div>
                <span className="w-8 text-right font-semibold text-slate-700">{s.distribution[n]}</span>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel title={t('ux.fbByRole')}>
          {Object.keys(s.by_role || {}).length === 0 ? <Empty>{t('ux.fbNone')}</Empty> : (
            <ul className="divide-y divide-slate-100">
              {Object.entries(s.by_role).map(([role, v]) => (
                <li key={role} className="flex items-center justify-between py-2 text-sm">
                  <span className="text-slate-700">{role}</span>
                  <span className="flex items-center gap-2"><StarRow n={Math.round(v.average)} size={13} /><b className="text-slate-900">{v.average}</b><span className="text-slate-400">({v.count})</span></span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      <Panel title={t('ux.fbComments')} right={<Segmented value={status} onChange={setStatus} options={[
        { value: '', label: t('ux.fbAll') }, { value: 'new', label: t('ux.fbSt.new') }, { value: 'read', label: t('ux.fbSt.read') }, { value: 'done', label: t('ux.fbSt.done') }]} />}>
        {(data.items || []).length === 0 ? <Empty>{t('ux.fbNone')}</Empty> : (
          <ul className="space-y-3">
            {data.items.map((f) => (
              <li key={f.id} className={`rounded-xl border p-4 ${f.status === 'new' ? 'border-slate-200 bg-slate-50' : 'border-slate-200'}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <StarRow n={f.rating} />
                    <span className="badge-gray">{f.role || '—'}</span>
                    <span className="badge-gray">{t(`ux.fbCtx.${f.context || 'settings'}`)}</span>
                    {f.page && <span className="text-xs text-slate-400">{f.page}</span>}
                  </div>
                  <span className="text-xs text-slate-500">{dateTime ? dateTime(f.created_at) : new Date(f.created_at).toLocaleString()}</span>
                </div>
                {f.comment ? <p className="mt-2 whitespace-pre-line text-[15px] text-slate-800">{f.comment}</p> : <p className="mt-2 text-sm italic text-slate-400">{t('ux.fbNoComment')}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  {f.user ? <button onClick={() => onOpenUser?.(f.user.id)} className="text-sm font-medium text-brand-600 hover:underline">{f.user.name || f.user.email}</button>
                    : <span className="text-sm text-slate-400">{t('ux.fbErased')}</span>}
                  <span className="ml-auto flex gap-1.5">
                    {f.status !== 'read' && f.status !== 'done' && <button onClick={() => mark(f, 'read')} className="btn-secondary btn-sm">{t('ux.fbMarkRead')}</button>}
                    {f.status !== 'done' ? <button onClick={() => mark(f, 'done')} className="btn-secondary btn-sm"><Check size={14} />{t('ux.fbMarkDone')}</button>
                      : <button onClick={() => mark(f, 'new')} className="btn-ghost btn-sm">{t('ux.fbReopen')}</button>}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
