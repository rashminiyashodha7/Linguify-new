import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Trophy, Shield, MessageSquare, CheckCircle2, Lock, Eye, EyeOff, GraduationCap } from 'lucide-react';
import { getPrivacy, setPrivacy, setShareSessions } from '../../api/auth';
import { fetchMyClasses, fetchReviews } from '../../api/portal';
import { useI18n } from '../../i18n';

export const CRITERIA = ['fluency_coherence', 'lexical_resource', 'grammar'];
export const fmtScore = (score, pathway) => (score === null || score === undefined ? '—'
  : String(pathway || '').toUpperCase().includes('IELTS') ? Number(score).toFixed(1) : String(score));

/** Card heading: a small neutral icon, the title and an optional action on the right. (`color` is accepted for
 *  older callers but no longer tints the icon: one quiet style across every card.) */
// eslint-disable-next-line no-unused-vars
export function CardTitle({ icon: Icon, color, children, right, subtitle }) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="flex min-w-0 items-start gap-2.5">
        {Icon && <span className="icon-tile bg-slate-50 text-slate-500 ring-slate-200 dark:bg-white/5 dark:text-slate-300 dark:ring-white/10"><Icon size={16} /></span>}
        <div className="min-w-0 pt-1">
          <h2 className="section-title">{children}</h2>
          {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
        </div>
      </div>
      {right}
    </div>
  );
}

// Professional milestones (thesis 3.6.6): each reflects real practice or growth, not points
export function Milestones({ items }) {
  const { t } = useI18n();
  return (
    <div className="card card-pad">
      <CardTitle icon={Trophy} color="text-amber-500">{t('dash.milestones')}</CardTitle>
      <ul className="divide-y divide-slate-100">
        {(items || []).map((a) => (
          <li key={a.id} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
            {a.earned ? <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-600" /> : <Lock size={18} className="mt-0.5 shrink-0 text-slate-300" />}
            <div className="min-w-0 flex-1">
              <div className={`text-sm font-semibold ${a.earned ? 'text-slate-900' : 'text-slate-500'}`}>{t(`ms.${a.id}`)}</div>
              <div className="text-xs text-slate-500">{t(`ms.${a.id}Text`)}</div>
            </div>
            {a.earned && <span className="badge-green shrink-0">{t('site.earned')}</span>}
          </li>
        ))}
      </ul>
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
          {/* a separate choice: the answers themselves (questions, transcripts, corrections) */}
          <label className="mt-4 flex items-start gap-2 text-sm text-slate-700">
            <input type="checkbox" className="mt-0.5 h-4 w-4" checked={!!state.share_sessions}
              onChange={async (e) => {
                setError('');
                try { setState((await setShareSessions(e.target.checked)).data); } catch (err) { setError(err.response?.data?.error || 'Could not change the setting.'); }
              }} />
            <span>{t('dash.shareSessions')}<span className="mt-0.5 block text-xs text-slate-400">{t('dash.shareSessionsNote')}</span></span>
          </label>
        </>
      ) : <p className="text-sm text-slate-500">{t('dash.schoolHidden')}</p>}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

// Teachers' replies to the learner's messages
/** My classes at a glance: classes joined, unread teacher messages and the latest reviews (full view: /classes). */
export function TeacherReplies() {
  const { t } = useI18n();
  const [classes, setClasses] = useState(null);
  const [reviews, setReviews] = useState([]);
  useEffect(() => {
    fetchMyClasses().then((r) => setClasses(r.data.classes || [])).catch(() => setClasses([]));
    fetchReviews().then((r) => setReviews((r.data.requests || []).filter((x) => x.status !== 'withdrawn').slice(0, 3))).catch(() => {});
  }, []);
  if (classes === null) return null;
  const unread = classes.reduce((n, c) => n + c.unread, 0);
  return (
    <div className="card card-pad">
      <CardTitle icon={GraduationCap}>{t('cls.title')}</CardTitle>
      {classes.length === 0 ? (
        <>
          <p className="text-sm text-slate-600">{t('cls.cardEmpty')}</p>
          <Link to="/classes?join=" className="btn-primary btn-sm mt-3">{t('dash.joinClass')}</Link>
        </>
      ) : (
        <>
          <ul className="space-y-2">
            {classes.slice(0, 3).map((c) => (
              <li key={c.class_code} className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm">
                <span className="min-w-0"><span className="block truncate font-semibold text-slate-800">{c.class_name}</span>
                  <span className="block truncate text-xs text-slate-500">{c.teacher?.name}</span></span>
                {c.unread > 0 && <span className="badge-red shrink-0">{c.unread}</span>}
              </li>
            ))}
          </ul>
          {reviews.length > 0 && (
            <ul className="mt-3 space-y-1.5 text-sm">
              {reviews.map((r) => (
                <li key={r.id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-slate-600">{t('cls.assessmentOf', { date: r.summary?.date })}</span>
                  <span className={r.status === 'reviewed' ? 'badge-green' : 'badge-amber'}>{t(`cls.st.${r.status}`)}</span>
                </li>
              ))}
            </ul>
          )}
          <Link to={unread ? '/classes?tab=messages' : '/classes'} className="btn-secondary btn-sm mt-4 w-full">
            {unread ? t('chat.unreadN', { n: unread }) : t('cls.open')}
          </Link>
        </>
      )}
    </div>
  );
}
