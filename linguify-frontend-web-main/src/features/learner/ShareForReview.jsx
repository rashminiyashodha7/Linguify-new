import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Send, UserCheck, KeyRound, CheckCircle2, Loader2, GraduationCap, ClipboardCheck } from 'lucide-react';
import { fetchMyClasses, fetchReviews, requestReview } from '../../api/portal';
import { useI18n } from '../../i18n';
import { JoinClassDialog, TeacherBadge } from './MyClasses';

/** After an assessment (and on its report): "Send this assessment, with the full report, to my teacher for a
 *  review?" Not in a class: the learner is asked to join one first. One class: it goes to that teacher. Several
 *  classes: the learner chooses which teacher. Nothing is shared unless the learner says yes. */
export default function ShareForReview({ sessionId, compact = false, onDone }) {
  const { t } = useI18n();
  const [state, setState] = useState('ask'); // ask | loading | pick | none | sent | dismissed
  const [classes, setClasses] = useState([]);
  const [chosen, setChosen] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [join, setJoin] = useState(false);
  const [sent, setSent] = useState([]);

  // already shared with some classes (on the report page)
  useEffect(() => {
    if (!sessionId) return;
    fetchReviews({ session_id: sessionId }).then((r) => setSent((r.data.requests || []).filter((x) => x.status !== 'withdrawn'))).catch(() => {});
  }, [sessionId]);

  const start = async () => {
    setState('loading'); setError('');
    try {
      const r = await fetchMyClasses();
      const list = (r.data.classes || []).filter((c) => !sent.some((s) => s.class_code === c.class_code));
      setClasses(list);
      if (!(r.data.classes || []).length) setState('none');
      else if (!list.length) setState('sent');
      else { setChosen(list.length === 1 ? list[0].class_code : ''); setState('pick'); }
    } catch {
      setError(t('chat.failed')); setState('ask');
    }
  };
  const send = async () => {
    setBusy(true); setError('');
    try {
      const r = await requestReview({ session_id: sessionId, class_code: chosen, note });
      setSent((x) => [...x, { ...r.data.request, teacher: r.data.teacher, class_name: r.data.class_name }]);
      setState('sent');
      onDone?.();
    } catch (err) {
      const code = err.response?.data?.code;
      if (code === 'not_enrolled') setState('none');
      setError(err.response?.data?.error || t('chat.failed'));
    }
    setBusy(false);
  };

  if (state === 'dismissed') return null;
  const box = `rounded-xl border border-slate-200 bg-white shadow-card ${compact ? 'p-4' : 'p-5'}`;

  if (state === 'sent' || (state === 'ask' && sent.length && compact)) {
    return (
      <div className={`${box} border-l-4 !border-l-emerald-600`}>
        <div className="flex items-start gap-3">
          <CheckCircle2 size={20} className="mt-0.5 shrink-0 text-emerald-600" />
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-slate-900">{t('share.sentTitle')}</p>
            <p className="mt-0.5 text-sm text-slate-600">{t('share.sentText')}</p>
            <ul className="mt-3 divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
              {sent.map((s) => (
                <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2">
                  <span className="min-w-0 text-slate-800"><span className="font-medium">{s.class_name}</span><span className="text-slate-500"> · {s.teacher?.name}</span></span>
                  <span className="badge-gray">{t(`cls.st.${s.status}`)}</span>
                </li>
              ))}
            </ul>
            <Link to="/classes?tab=reviews" className="btn-secondary btn-sm mt-3"><ClipboardCheck size={15} />{t('share.track')}</Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={box}>
      <div className="flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600"><UserCheck size={18} /></span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-slate-900">{t('share.rvTitle')}</p>
          <p className="mt-0.5 text-sm text-slate-600">{t('share.rvText')}</p>
          {sent.length > 0 && <p className="mt-1 text-xs text-slate-500">{t('share.already', { list: sent.map((s) => s.class_name).join(', ') })}</p>}
        </div>
      </div>

      {(state === 'ask' || state === 'loading') && (
        <div className="mt-4 flex flex-wrap gap-2">
          <button onClick={start} disabled={state === 'loading'} className="btn-primary btn-sm">
            {state === 'loading' ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}{t('share.yes')}
          </button>
          <button onClick={() => setState('dismissed')} className="btn-ghost btn-sm">{t('share.no')}</button>
        </div>
      )}

      {state === 'none' && (
        <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
          <p className="flex items-center gap-2 font-semibold text-slate-900"><GraduationCap size={16} className="text-slate-500" />{t('share.noClassTitle')}</p>
          <p className="mt-1">{t('share.noClassText')}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button onClick={() => setJoin(true)} className="btn-primary btn-sm"><KeyRound size={15} />{t('dash.joinClass')}</button>
            <button onClick={() => setState('dismissed')} className="btn-ghost btn-sm">{t('share.later')}</button>
          </div>
        </div>
      )}

      {state === 'pick' && (
        <div className="mt-4 space-y-3">
          {classes.length > 1 && <p className="text-sm font-semibold text-slate-700">{t('share.choose')}</p>}
          <div className="space-y-2" role="radiogroup">
            {classes.map((c) => (
              <label key={c.class_code} className={`flex cursor-pointer items-center gap-3 rounded-lg border bg-white p-3 transition-colors ${chosen === c.class_code ? 'border-brand-600 bg-slate-50' : 'border-slate-200 hover:border-slate-300'}`}>
                <input type="radio" name="share-class" className="h-4 w-4 accent-brand-600" checked={chosen === c.class_code} onChange={() => setChosen(c.class_code)} />
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold text-slate-900">{c.class_name}</span>
                  <span className="block truncate text-xs text-slate-500">{c.teacher?.name}{c.teacher?.institution ? ` · ${c.teacher.institution}` : ''}</span>
                </span>
                <TeacherBadge teacher={c.teacher} small />
              </label>
            ))}
          </div>
          <div>
            <label className="label" htmlFor={`note-${sessionId}`}>{t('share.note')}</label>
            <textarea id={`note-${sessionId}`} rows={2} maxLength={1000} className="input resize-y text-sm" value={note}
              onChange={(e) => setNote(e.target.value)} placeholder={t('share.notePh')} />
          </div>
          <p className="text-xs text-slate-500">{t('share.privacy')}</p>
          <div className="flex flex-wrap gap-2">
            <button onClick={send} disabled={busy || !chosen} className="btn-primary btn-sm">{busy ? <Loader2 size={15} className="animate-spin" /> : <Send size={15} />}{t('share.send')}</button>
            <button onClick={() => setState('dismissed')} className="btn-ghost btn-sm">{t('common.cancel')}</button>
          </div>
        </div>
      )}
      {error && <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 p-2.5 text-sm text-red-700">{error}</p>}
      <JoinClassDialog open={join} onClose={() => setJoin(false)} onJoined={() => { setJoin(false); start(); }} />
    </div>
  );
}
