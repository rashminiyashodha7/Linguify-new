import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Target, Briefcase, Send, Link2, Copy, Check, CheckCircle2, AlertTriangle, Clock, Mic } from 'lucide-react';
import { getShare, setShare } from '../../api/auth';
import { fetchMyScreenings, declineScreening } from '../../api/portal';
import { useI18n } from '../../i18n';
import useLiveRefresh from '../../utils/live';
import { CardTitle, fmtScore } from './LearnerInsights';
import { GOALS, BANDS } from './GoalSetup';
import { RecruiterLine } from '../portal/Decision';
import { ReportButton } from './EvidenceSharing';

const GOAL_LABEL = Object.fromEntries(GOALS);
const STATUS_STYLE = {
  reached: 'border-emerald-200 bg-emerald-50 text-emerald-800', on_track: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  at_risk: 'border-amber-200 bg-amber-50 text-amber-800', date_passed: 'border-amber-200 bg-amber-50 text-amber-800',
};
const DELIVERY_STYLE = { good: 'bg-emerald-50 text-emerald-700', developing: 'bg-amber-50 text-amber-700', focus: 'bg-red-50 text-red-700' };
const isIelts = (p) => String(p || '').toUpperCase() === 'IELTS';
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : '');

export const LevelChip = ({ level, muted }) => (
  <span className={`inline-flex rounded-md px-2 py-0.5 text-xs font-bold ${muted ? 'bg-slate-100 text-slate-500' : 'bg-brand-50 text-brand-700'}`}>{level || '—'}</span>
);

export function CompetencyList({ items, pathway }) {
  const { t } = useI18n();
  if (!items?.length) return null;
  return (
    <ul className="space-y-1.5">
      {items.map((c) => (
        <li key={c.key} className="flex items-center justify-between gap-3 text-sm">
          <span className="text-slate-700">{t(`wp.c.${c.key}`)}</span>
          <span className="flex items-center gap-2 text-xs text-slate-400">
            {t('wp.answers', { n: c.answers })}
            <span className="text-slate-500">{fmtScore(c.score, pathway)}</span>
            <LevelChip level={c.level} />
          </span>
        </li>
      ))}
    </ul>
  );
}

// The learner's own goal and how far they are from it
export function GoalCard({ goal, pathway }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const edit = <button onClick={() => navigate('/goal')} className="btn-ghost btn-sm">{t('goal.edit')}</button>;
  if (!goal?.goal) {
    return (
      <div className="card card-pad">
        <CardTitle icon={Target} color="text-rose-600">{t('goal.card')}</CardTitle>
        <p className="text-sm text-slate-500">{t('goal.none')}</p>
        <button onClick={() => navigate('/goal')} className="btn-primary btn-sm mt-4">{t('goal.set')}</button>
      </div>
    );
  }
  const unit = isIelts(pathway) ? '' : '';
  const num = (v) => (v === null || v === undefined ? '—' : isIelts(pathway) ? Number(v).toFixed(2) : Number(v).toFixed(1));
  return (
    <div className="card card-pad">
      <CardTitle icon={Target} color="text-rose-600" right={edit}>{t('goal.card')}</CardTitle>
      <div className="text-sm font-semibold text-slate-900">{t(GOAL_LABEL[goal.goal] || goal.goal)}</div>
      {goal.target_level && (
        <div className="mt-1 text-sm text-slate-600">
          {t('goal.targetLabel')}: CEFR {goal.target_level}{isIelts(pathway) ? ` (${t('goal.targetBand', { band: BANDS[goal.target_level] })})` : ''}
          {goal.target_date ? ` ${t('goal.by', { date: fmtDate(goal.target_date) })}` : ''}
        </div>
      )}
      <p className={`mt-3 rounded-xl border p-3 text-sm ${STATUS_STYLE[goal.status] || 'border-slate-200 bg-slate-50 text-slate-700'}`}>
        {t(`goal.st.${goal.status}`)}
      </p>
      {goal.current_level && goal.status !== 'reached' && (
        <ul className="mt-3 space-y-1 text-xs text-slate-500">
          <li>{t('goal.now')}: CEFR {goal.current_level} ({fmtScore(goal.current_score, pathway)}) → {t('goal.targetLabel')}: {fmtScore(goal.target_score, pathway)}{unit}</li>
          {goal.pace_per_week !== null && goal.pace_per_week !== undefined && <li>{t('goal.pace', { v: num(goal.pace_per_week) })}</li>}
          {goal.needed_per_week !== undefined && <li>{t('goal.needed', { v: num(goal.needed_per_week) })}</li>}
          {goal.weeks_left !== undefined && <li>{t('goal.weeksLeft', { n: Math.round(goal.weeks_left) })}</li>}
          {goal.weeks_at_this_pace !== undefined && <li>{t('goal.weeksAtPace', { n: Math.round(goal.weeks_at_this_pace) })}</li>}
        </ul>
      )}
    </div>
  );
}

// Workplace and interview speaking: levels per CEFR workplace scale, separate from the general level
export function WorkplaceCard({ workplace }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  if (!workplace?.available && !workplace?.workplace) return null;
  const wp = workplace.workplace;
  const gen = workplace.general;
  const pathway = wp?.pathway || gen?.pathway;
  const div = workplace.divergence;
  return (
    <div className="card card-pad">
      <CardTitle icon={Briefcase} color="text-sky-600">{t('wp.title')}</CardTitle>
      <p className="text-sm text-slate-500 leading-relaxed">{t('wp.text')}</p>
      {wp ? (
        <div className="mt-4 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div className="rounded-xl bg-slate-50 p-3">
              <div className="text-xs text-slate-500">{t('wp.general')}</div>
              <div className="mt-1 flex items-center gap-2 font-bold text-slate-900">{gen ? fmtScore(gen.score, pathway) : '—'} <LevelChip level={gen?.level} muted /></div>
            </div>
            <div className="rounded-xl bg-sky-50 p-3">
              <div className="text-xs text-sky-700">{t('wp.workplace')}</div>
              <div className="mt-1 flex items-center gap-2 font-bold text-slate-900">{fmtScore(wp.score, pathway)} <LevelChip level={wp.level} /></div>
            </div>
          </div>
          {div !== null && div !== undefined && <p className="text-xs text-slate-500">{t(div > 0 ? 'wp.divUp' : div < 0 ? 'wp.divDown' : 'wp.divSame')}</p>}
          <div>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">{t('wp.competencies')}</div>
            <CompetencyList items={workplace.competencies} pathway={pathway} />
          </div>
          {workplace.delivery?.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {workplace.delivery.map((d) => <span key={d.name} className={`rounded-md px-2 py-0.5 text-xs font-medium ${DELIVERY_STYLE[d.status] || ''}`}>{t(`coach.dim.${d.name}`)}</span>)}
            </div>
          )}
        </div>
      ) : <p className="mt-3 text-sm text-slate-400">{t('wp.none')}</p>}
      {workplace.available && (
        <button onClick={() => navigate('/speaking-room?track=workplace')} className="btn-primary btn-sm mt-5 w-full"><Mic size={15} />{t('wp.start')}</button>
      )}
    </div>
  );
}

// Role-specific screening tasks recruiters sent to this learner
export function ScreeningInvites() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const load = () => fetchMyScreenings().then((r) => setItems(r.data.screenings || [])).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  useLiveRefresh(load);
  if (!items.length) return null;
  const decline = async (id) => { try { await declineScreening(id); } finally { load(); } };
  return (
    <div className="card card-pad">
      <CardTitle icon={Send} color="text-violet-600">{t('scr.title')}</CardTitle>
      <p className="mb-4 text-sm text-slate-500">{t('scr.text')}</p>
      <div className="space-y-3">
        {items.map((s) => (
          <div key={s.id} className="rounded-xl border border-slate-200 p-3.5 text-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-900">{s.role_title}</div>
                {s.recruiter ? <div className="mt-1"><RecruiterLine recruiter={s.recruiter} /></div>
                  : <div className="text-xs text-slate-500">{t('scr.from', { name: s.recruiter_name })}</div>}
              </div>
              <span className={`badge-${s.status === 'completed' ? 'green' : s.status === 'invited' ? 'brand' : 'gray'} shrink-0`}>{t(`scr.st.${s.status}`)}</span>
            </div>
            {s.message && <p className="mt-2 text-slate-600" lang="en">“{s.message}”</p>}
            {s.status === 'started' && (
              <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs text-slate-700">{t('site.scrStarted')}</p>
            )}
            {s.status === 'completed' && !s.decision && (
              <p className="mt-2 flex gap-2 rounded-lg border border-slate-200 bg-white p-2.5 text-xs text-slate-700">
                <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-emerald-600" />
                {t('site.scrSubmitted', { org: s.recruiter?.organisation || s.recruiter_name, date: fmtDate(s.completed_at) })}
              </p>
            )}
            {s.decision && (
              <div className={`mt-2 rounded-lg border border-l-4 bg-white p-2.5 text-xs ${s.decision === 'matched' ? 'border-slate-200 !border-l-emerald-600' : 'border-slate-200 !border-l-slate-400'}`}>
                <p className="font-semibold text-slate-900">{t(s.decision === 'matched' ? 'site.scrMatched' : 'site.scrNotMatched', { org: s.recruiter?.organisation || s.recruiter_name })}</p>
                {s.decision_note && <p className="mt-1 text-slate-700" lang="en">“{s.decision_note}”</p>}
                <p className="mt-1 text-slate-500">{fmtDate(s.decided_at)}</p>
              </div>
            )}
            {s.status === 'invited' && (
              <>
                <p className="mt-2 flex gap-1.5 text-xs text-slate-500"><Clock size={13} className="mt-0.5 shrink-0" />{t('scr.until', { date: fmtDate(s.expires_at) })}</p>
                <p className="mt-2 rounded-lg bg-amber-50 p-2.5 text-xs text-amber-800">{t('scr.consent')}</p>
                {s.recruiter && !s.recruiter.verified && <p className="mt-2 rounded-lg bg-amber-50 p-2.5 text-xs text-amber-800">{t('trust.caution')}</p>}
                <div className="mt-3 flex gap-2">
                  <button onClick={() => decline(s.id)} className="btn-secondary btn-sm flex-1">{t('scr.decline')}</button>
                  <button onClick={() => navigate(`/speaking-room?screening=${s.id}&role=${encodeURIComponent(s.role_title)}`)} className="btn-primary btn-sm flex-[2]">{t('scr.start')}</button>
                </div>
              </>
            )}
            {s.recruiter_id && <div className="mt-2"><ReportButton recruiterId={s.recruiter_id} refId={s.id} onDone={load} /></div>}
          </div>
        ))}
      </div>
    </div>
  );
}

// Opt-in public link to the verified speaking profile (CV, LinkedIn); adults only
export function ShareProfileCard() {
  const { t } = useI18n();
  const [state, setState] = useState(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { getShare().then((r) => setState(r.data)).catch(() => setState(null)); }, []);
  if (!state || !state.can_share) return null;
  const update = async (data) => {
    setError('');
    try { setState((await setShare(data)).data); } catch (e) { setError(e.response?.data?.error || 'Could not change the link.'); }
  };
  const url = state.path ? `${window.location.origin}${state.path}` : '';
  const copy = async () => {
    try { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch { /* clipboard blocked */ }
  };
  const settings = state.settings || {};
  return (
    <div className="card card-pad">
      <CardTitle icon={Link2} color="text-sky-600">{t('share.title')}</CardTitle>
      <p className="text-sm text-slate-500">{t('share.text')}</p>
      {state.enabled ? (
        <div className="mt-4 space-y-3">
          <div className="flex gap-2">
            <input readOnly value={url} className="input !py-2 text-xs" onFocus={(e) => e.target.select()} />
            <button onClick={copy} className="btn-secondary btn-sm shrink-0" title={t('share.copy')}>{copied ? <Check size={15} /> : <Copy size={15} />}</button>
          </div>
          {[['show_name', 'share.showName'], ['show_workplace', 'share.showWorkplace'], ['show_criteria', 'share.showCriteria'],
            ['show_sessions', 'share.showSessions']].map(([k, key]) => (
            <label key={k} className="flex items-center gap-2 text-sm text-slate-700">
              <input type="checkbox" className="h-4 w-4" checked={!!settings[k]} onChange={(e) => update({ settings: { ...settings, [k]: e.target.checked } })} />
              {t(key)}
            </label>
          ))}
          <p className="text-xs text-slate-400">{t('share.linkedin')}</p>
          <div className="flex gap-2">
            <button onClick={() => update({ enabled: true, regenerate: true })} className="btn-secondary btn-sm flex-1">{t('share.newLink')}</button>
            <button onClick={() => update({ enabled: false })} className="btn-secondary btn-sm flex-1">{t('share.off')}</button>
          </div>
        </div>
      ) : (
        <button onClick={() => update({ enabled: true })} className="btn-success btn-sm mt-4 w-full"><Link2 size={15} />{t('share.on')}</button>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export const StatusIcon = ({ ok }) => (ok ? <CheckCircle2 size={14} className="text-emerald-600" /> : <AlertTriangle size={14} className="text-amber-600" />);
