import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useNavigate } from 'react-router-dom';
import {
  Bell, CheckCheck, X, Sparkles, ShieldAlert, FileBarChart2, Target, Briefcase, MessageSquare, ClipboardCheck,
  UserCheck, Megaphone, Inbox,
} from 'lucide-react';
import { fetchNotices, fetchNoticeSummary, markNoticesRead, markNoticesSeen, deleteNotice } from '../../api/engagement';
import { useI18n } from '../../i18n';

const POLL_MS = 15000;      // while the tab is visible
const TOAST_MS = 6000;
const KIND = {
  welcome: [Sparkles, 'text-brand-600 bg-brand-50'],
  account: [UserCheck, 'text-emerald-600 bg-emerald-50'],
  security: [ShieldAlert, 'text-red-600 bg-red-50'],
  results: [FileBarChart2, 'text-brand-600 bg-brand-50'],
  goal: [Target, 'text-violet-600 bg-violet-50'],
  recruiter_requests: [Briefcase, 'text-amber-700 bg-amber-50'],
  request_responses: [Briefcase, 'text-amber-700 bg-amber-50'],
  teacher_messages: [MessageSquare, 'text-sky-700 bg-sky-50'],
  review: [ClipboardCheck, 'text-emerald-600 bg-emerald-50'],
  product_updates: [Megaphone, 'text-slate-600 bg-slate-100'],
};

export function timeAgo(iso, t) {
  if (!iso) return '';
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return t('ux.justNow');
  if (s < 3600) return t('ux.minAgo', { n: Math.floor(s / 60) });
  if (s < 86400) return t('ux.hAgo', { n: Math.floor(s / 3600) });
  if (s < 86400 * 7) return t('ux.dAgo', { n: Math.floor(s / 86400) });
  return new Date(iso).toLocaleDateString();
}

// other tabs of the same browser learn about reads at once (no second "new" badge in another tab)
const channel = typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('linguify-notices') : null;

/** Short pop-ups in the corner when a new notice arrives while the user is in the app. */
function Toasts({ items, onOpen, onClose }) {
  const { t } = useI18n();
  if (!items.length) return null;
  return createPortal(
    <div className="pointer-events-none fixed bottom-4 right-4 z-[80] flex w-[min(92vw,22rem)] flex-col gap-2" aria-live="polite">
      {items.map((n) => {
        const [Icon, tone] = KIND[n.kind] || KIND.account;
        return (
          <div key={n.id} className="pointer-events-auto flex gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-2xl animate-fade-up">
            <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${tone}`}><Icon size={17} /></span>
            <button type="button" onClick={() => onOpen(n)} className="min-w-0 flex-1 text-left">
              <p className="text-sm font-semibold text-slate-900">{n.title}</p>
              {n.body && <p className="mt-0.5 line-clamp-2 text-[13px] text-slate-500">{n.body}</p>}
            </button>
            <button type="button" onClick={() => onClose(n.id)} className="h-7 w-7 shrink-0 rounded-lg text-slate-400 hover:bg-slate-100" aria-label={t('common.close')}><X size={15} className="mx-auto" /></button>
          </div>
        );
      })}
    </div>,
    document.body,
  );
}

/** The bell in the top bar: in-app notices (results ready, a teacher's reply, a recruiter's request, security
 *  changes...). A cheap check runs every 15 seconds while the page is visible and at once when the user comes
 *  back to the tab; new notices also appear as a short pop-up. Opening the panel marks what it shows as read,
 *  so a notice is never "new" twice. */
export default function NotificationBell() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [data, setData] = useState({ items: [], unread: 0 });
  const [fresh, setFresh] = useState(() => new Set()); // read on this opening, still highlighted
  const [toasts, setToasts] = useState([]);
  const [loaded, setLoaded] = useState(false);
  const latest = useRef(null);
  const busy = useRef(false);
  const ref = useRef(null);

  const loadList = useCallback(async (announce) => {
    const r = await fetchNotices();
    const items = r.data.items || [];
    if (announce && latest.current != null) {
      const news = items.filter((n) => n.id > latest.current && !n.read).slice(0, 3);
      if (news.length) {
        setToasts((x) => [...news, ...x].slice(0, 3));
        news.forEach((n) => setTimeout(() => setToasts((x) => x.filter((y) => y.id !== n.id)), TOAST_MS));
        window.dispatchEvent(new CustomEvent('linguify:new-notices', { detail: news }));
      }
    }
    latest.current = r.data.latest_id ?? latest.current;
    setData({ items, unread: r.data.unread || 0 });
    setLoaded(true);
  }, []);

  const poll = useCallback(async (force = false) => {
    if (busy.current || (document.visibilityState === 'hidden' && !force)) return;
    busy.current = true;
    try {
      if (latest.current == null) { await loadList(false); return; }
      const s = await fetchNoticeSummary();
      if (s.data.latest_id !== latest.current) await loadList(true);
      else setData((d) => (d.unread === s.data.unread ? d : { ...d, unread: s.data.unread }));
    } catch { setLoaded(true); } finally { busy.current = false; }
  }, [loadList]);

  useEffect(() => {
    poll(true);
    const id = setInterval(poll, POLL_MS);
    const onVisible = () => document.visibilityState === 'visible' && poll();
    const onChange = () => { loadList(false).catch(() => {}); };
    const onMsg = (e) => { if (e.data === 'read') loadList(false).catch(() => {}); };
    document.addEventListener('visibilitychange', onVisible);
    window.addEventListener('focus', onVisible);
    window.addEventListener('linguify:notices', onChange);
    channel?.addEventListener('message', onMsg);
    return () => {
      clearInterval(id);
      document.removeEventListener('visibilitychange', onVisible);
      window.removeEventListener('focus', onVisible);
      window.removeEventListener('linguify:notices', onChange);
      channel?.removeEventListener('message', onMsg);
    };
  }, [poll, loadList]);

  // opening the panel marks everything in it as read (it keeps its highlight until the panel closes)
  useEffect(() => {
    if (!open) { setFresh(new Set()); return undefined; }
    const unread = data.items.filter((n) => !n.read);
    if (unread.length && latest.current) {
      setFresh(new Set(unread.map((n) => n.id)));
      setData((d) => ({ items: d.items.map((n) => ({ ...n, read: true })), unread: 0 }));
      markNoticesSeen(latest.current).then(() => channel?.postMessage('read')).catch(() => {});
    }
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc); };
  }, [open]);

  const markAll = () => {
    setData((d) => ({ items: d.items.map((n) => ({ ...n, read: true })), unread: 0 }));
    markNoticesRead().then(() => channel?.postMessage('read')).catch(() => {});
  };
  const openNotice = (n) => {
    setToasts((x) => x.filter((y) => y.id !== n.id));
    if (!n.read) {
      setData((d) => ({ items: d.items.map((x) => (x.id === n.id ? { ...x, read: true } : x)), unread: Math.max(0, d.unread - 1) }));
      markNoticesRead([n.id]).then(() => channel?.postMessage('read')).catch(() => {});
    }
    if (n.path) { setOpen(false); navigate(n.path); }
  };
  const remove = (e, n) => {
    e.stopPropagation();
    setData((d) => ({ items: d.items.filter((x) => x.id !== n.id), unread: d.unread - (n.read ? 0 : 1) }));
    deleteNotice(n.id).catch(() => {});
  };

  const unread = data.unread || 0;
  return (
    <div className="relative" ref={ref} data-guide="bell">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="dialog" aria-expanded={open}
        aria-label={unread ? t('ux.bellUnread', { n: unread }) : t('ux.bell')} title={t('ux.bell')}
        className="relative grid h-10 w-10 place-items-center rounded-full text-slate-600 transition hover:bg-slate-100 hover:text-slate-900">
        <Bell size={20} className={unread ? 'origin-top animate-[bell_1s_ease-in-out_1]' : ''} />
        {unread > 0 && (
          <span className="absolute right-1 top-1 grid min-w-[1.15rem] place-items-center rounded-full bg-red-500 px-1 text-[10px] font-bold leading-[1.15rem] text-white ring-2 ring-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>
      {open && (
        <div role="dialog" aria-label={t('ux.bell')}
          className="fixed inset-x-3 top-16 z-50 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-2xl animate-fade-up sm:absolute sm:inset-x-auto sm:right-0 sm:top-auto sm:mt-2 sm:w-[24rem]">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
            <div className="font-semibold text-slate-900">{t('ux.bell')}{fresh.size > 0 && <span className="ml-2 badge-red">{t('ux.newCount', { n: fresh.size })}</span>}</div>
            {unread > 0 && <button onClick={markAll} className="btn-ghost btn-sm"><CheckCheck size={15} />{t('ux.markAll')}</button>}
          </div>
          <div className="max-h-[min(70vh,28rem)] overflow-y-auto">
            {!loaded ? (
              <div className="space-y-2 p-4">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-14" />)}</div>
            ) : data.items.length === 0 ? (
              <div className="px-6 py-10 text-center">
                <Inbox size={34} className="mx-auto text-slate-300" />
                <p className="mt-3 font-medium text-slate-700">{t('ux.noNotices')}</p>
                <p className="mt-1 text-sm text-slate-500">{t('ux.noNoticesText')}</p>
              </div>
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.items.map((n) => {
                  const [Icon, tone] = KIND[n.kind] || KIND.account;
                  const isNew = !n.read || fresh.has(n.id);
                  return (
                    <li key={n.id}>
                      <div role="button" tabIndex={0} onClick={() => openNotice(n)} onKeyDown={(e) => e.key === 'Enter' && openNotice(n)}
                        className={`group flex cursor-pointer gap-3 px-4 py-3 transition hover:bg-slate-50 ${isNew ? 'bg-slate-50' : ''}`}>
                        <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${tone}`}><Icon size={17} /></span>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-start gap-2">
                            <p className={`flex-1 text-sm ${isNew ? 'font-semibold text-slate-900' : 'text-slate-700'}`}>{n.title}</p>
                            {isNew && <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-600" aria-label={t('ux.unread')} />}
                          </div>
                          {n.body && <p className="mt-0.5 text-[13px] leading-snug text-slate-500">{n.body}</p>}
                          <p className="mt-1 text-xs text-slate-400">{timeAgo(n.created_at, t)}</p>
                        </div>
                        <button onClick={(e) => remove(e, n)} aria-label={t('ux.remove')} title={t('ux.remove')}
                          className="h-7 w-7 shrink-0 rounded-lg text-slate-400 opacity-0 transition hover:bg-slate-100 hover:text-slate-700 focus:opacity-100 group-hover:opacity-100">
                          <X size={15} className="mx-auto" />
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
          <div className="border-t border-slate-100 px-4 py-2.5 text-center text-xs text-slate-500">
            {t('ux.noticeFooter')} <button onClick={() => { setOpen(false); navigate('/settings/notifications'); }} className="font-semibold text-brand-600 hover:underline">{t('ux.emailSettings')}</button>
          </div>
        </div>
      )}
      <Toasts items={open ? [] : toasts} onOpen={openNotice} onClose={(id) => setToasts((x) => x.filter((y) => y.id !== id))} />
    </div>
  );
}
