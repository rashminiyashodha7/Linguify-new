import React, { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Star, X, Loader2, CheckCircle2, MessageSquareHeart } from 'lucide-react';
import { askFeedback, dismissFeedback, sendFeedback } from '../../api/engagement';
import { useI18n } from '../../i18n';
import { useAuth } from '../../context/AuthContext';

const AFTER_KEY = 'linguify.feedbackAfter';      // set when an assessment is completed
const DAYS_KEY = 'linguify.visitDays';           // distinct days this browser was used
const VISITS_FOR_PROMPT = 5;

/** Marks that an assessment was just completed: the rating prompt may appear on the next page (never during the
 *  test itself). Called by the speaking room. */
export function feedbackAfterAssessment() {
  try { sessionStorage.setItem(AFTER_KEY, '1'); } catch { /* ignore */ }
}

function countVisitDay() {
  try {
    const today = new Date().toISOString().slice(0, 10);
    const days = JSON.parse(localStorage.getItem(DAYS_KEY) || '[]');
    if (!days.includes(today)) days.push(today);
    const kept = days.slice(-30);
    localStorage.setItem(DAYS_KEY, JSON.stringify(kept));
    return kept.length;
  } catch { return 0; }
}

export function Stars({ value, onChange, size = 30, label }) {
  const { t } = useI18n();
  const [hover, setHover] = useState(0);
  const shown = hover || value;
  return (
    <div role="radiogroup" aria-label={label || t('ux.fbRate')} className="flex items-center gap-1" onMouseLeave={() => setHover(0)}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} type="button" role="radio" aria-checked={value === n} aria-label={t(`ux.star${n}`)} title={t(`ux.star${n}`)}
          onMouseEnter={() => setHover(n)} onFocus={() => setHover(n)} onBlur={() => setHover(0)} onClick={() => onChange(n)}
          className="rounded-lg p-0.5 transition hover:scale-110">
          <Star size={size} className={n <= shown ? 'fill-amber-400 text-amber-400' : 'text-slate-300'} strokeWidth={1.6} />
        </button>
      ))}
    </div>
  );
}

/** Rating and an optional short comment. Used by the occasional prompt and, always available, in Settings. */
export function FeedbackForm({ context = 'settings', onDone, compact = false }) {
  const { t } = useI18n();
  const location = useLocation();
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState('');
  const [state, setState] = useState({ busy: false, error: '', done: false });

  const submit = async (e) => {
    e.preventDefault();
    if (!rating) { setState({ busy: false, error: t('ux.fbChooseStars'), done: false }); return; }
    setState({ busy: true, error: '', done: false });
    try {
      await sendFeedback({ rating, comment: comment.trim(), context, page: location.pathname });
      setState({ busy: false, error: '', done: true });
      onDone?.(true);
    } catch (err) {
      setState({ busy: false, error: err.response?.data?.error || t('ux.fbFailed'), done: false });
    }
  };

  if (state.done) {
    return (
      <div className="flex items-start gap-3 rounded-xl bg-emerald-50 p-4 text-emerald-800">
        <CheckCircle2 size={20} className="mt-0.5 shrink-0" />
        <div><div className="font-semibold">{t('ux.fbThanks')}</div><p className="text-sm">{t('ux.fbThanksText')}</p></div>
      </div>
    );
  }
  const hintKey = rating ? (rating <= 2 ? 'ux.fbLow' : rating === 3 ? 'ux.fbMid' : 'ux.fbHigh') : null;
  return (
    <form onSubmit={submit} className="space-y-3">
      <div>
        <Stars value={rating} onChange={setRating} size={compact ? 28 : 34} />
        <p className="mt-1 h-5 text-sm font-medium text-amber-700">{rating ? t(`ux.star${rating}`) : ''}</p>
      </div>
      {(rating > 0 || !compact) && (
        <div>
          <label htmlFor={`fb-${context}`} className="label">{hintKey ? t(hintKey) : t('ux.fbComment')}</label>
          <textarea id={`fb-${context}`} rows={compact ? 3 : 4} maxLength={1000} className="input resize-none" value={comment}
            onChange={(e) => setComment(e.target.value)} placeholder={t('ux.fbPlaceholder')} />
          <p className="hint">{t('ux.fbPrivacy')}</p>
        </div>
      )}
      {state.error && <p role="alert" className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{state.error}</p>}
      <button disabled={state.busy || !rating} className={`btn-primary ${compact ? 'w-full' : ''}`}>
        {state.busy && <Loader2 size={16} className="animate-spin" />}{t('ux.fbSend')}
      </button>
    </form>
  );
}

/** The occasional rating prompt: a small card in the corner (not a blocking window). The server decides whether to
 *  ask, so it appears rarely: after a finished assessment or after several days of use, at most once in 14 days,
 *  not for 60 days after a rating, and it stops for half a year after three "Not now" answers. */
export function FeedbackHost() {
  const { t } = useI18n();
  const { user } = useAuth();
  const location = useLocation();
  const [show, setShow] = useState(null); // trigger name while shown
  const asked = useRef(false);

  useEffect(() => {
    if (!user || user.role === 'Admin' || asked.current) return undefined;
    // never inside the speaking test, the first-visit guide or the goal set-up
    if (['/speaking-room', '/goal'].includes(location.pathname)) return undefined;
    if (!user.ui_prefs?.guide_done) return undefined;
    let trigger = null;
    try { if (sessionStorage.getItem(AFTER_KEY) === '1') trigger = 'after_assessment'; } catch { /* ignore */ }
    if (!trigger && countVisitDay() >= VISITS_FOR_PROMPT) trigger = 'visits';
    if (!trigger) return undefined;
    asked.current = true;
    const timer = setTimeout(() => {
      try { sessionStorage.removeItem(AFTER_KEY); } catch { /* ignore */ }
      askFeedback(trigger).then((r) => r.data.ask && setShow(trigger)).catch(() => {});
    }, trigger === 'after_assessment' ? 2500 : 8000);
    return () => clearTimeout(timer);
  }, [user, location.pathname]);

  if (!show) return null;
  const notNow = () => { setShow(null); dismissFeedback().catch(() => {}); };
  return (
    <div role="dialog" aria-labelledby="fb-title"
      className="fixed inset-x-3 bottom-3 z-40 rounded-xl border border-slate-200 bg-white p-5 shadow-2xl animate-fade-up sm:inset-x-auto sm:bottom-5 sm:right-5 sm:w-[23rem]">
      <button onClick={notNow} className="btn-ghost absolute right-2 top-2 !p-2" aria-label={t('common.close')}><X size={17} /></button>
      <div className="mb-3 flex items-center gap-3 pr-6">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-amber-50 text-amber-600"><MessageSquareHeart size={20} /></span>
        <div>
          <h2 id="fb-title" className="font-semibold text-slate-900">{t(show === 'after_assessment' ? 'ux.fbTitleAfter' : 'ux.fbTitle')}</h2>
          <p className="text-xs text-slate-500">{t('ux.fbTakes')}</p>
        </div>
      </div>
      <FeedbackForm context={show} compact onDone={() => setTimeout(() => setShow(null), 2200)} />
      <button onClick={notNow} className="mt-2 w-full text-center text-xs font-medium text-slate-500 hover:text-slate-800">{t('ux.fbNotNow')}</button>
    </div>
  );
}
