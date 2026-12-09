import React, { useEffect, useState } from 'react';
import { Briefcase, Send, CheckCircle2, AlertTriangle, MinusCircle, ChevronDown, Loader2, ThumbsUp, ThumbsDown } from 'lucide-react';
import { createScreening, fetchScreenings, cancelScreening, decideScreening } from '../../api/portal';
import useLiveRefresh from '../../utils/live';
import { useI18n } from '../../i18n';

export const COMPETENCIES = ['interview', 'experience', 'putting_a_case', 'meetings', 'cooperation', 'information_exchange'];
const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const ROW_STYLE = {
  met: ['text-emerald-700 bg-emerald-50 border-emerald-200', CheckCircle2],
  below: ['text-amber-800 bg-amber-50 border-amber-200', AlertTriangle],
  not_assessed: ['text-slate-500 bg-slate-50 border-slate-200', MinusCircle],
};
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : '');

// The workplace scales a role needs (sent with the role requirement and the candidate search)
export function CompetencyPicker({ value, onChange }) {
  const { t } = useI18n();
  const toggle = (c) => onChange(value.includes(c) ? value.filter((x) => x !== c) : [...value, c]);
  return (
    <div>
      <div className="label">{t('rw.competencies')}</div>
      <div className="flex flex-wrap gap-2">
        {COMPETENCIES.map((c) => (
          <button key={c} type="button" aria-pressed={value.includes(c)} onClick={() => toggle(c)}
            className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${value.includes(c) ? 'border-brand-600 bg-brand-50 text-brand-800' : 'border-slate-200 text-slate-600 hover:border-slate-300'}`}>
            {t(`wp.c.${c}`)}
          </button>
        ))}
      </div>
      <p className="mt-1.5 text-[11px] text-slate-500">{t('rw.compHint')}</p>
    </div>
  );
}

// Per-scale match: met / below / not assessed, never one number
export function CompetencyMatch({ match, compact }) {
  const { t } = useI18n();
  if (!match) return null;
  return (
    <div className="mt-3">
      <div className="mb-1.5 text-xs font-semibold text-slate-700">{t('rw.match', { met: match.met, total: match.total })} · CEFR {match.required_level}</div>
      <div className={compact ? 'flex flex-wrap gap-1.5' : 'space-y-1.5'}>
        {match.rows.map((r) => {
          const [style, Icon] = ROW_STYLE[r.status] || ROW_STYLE.not_assessed;
          return (
            <div key={r.key} className={`flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] ${style}`} title={t(`rw.st.${r.status}`)}>
              <Icon size={12} />{t(`wp.c.${r.key}`)}{r.level ? ` · ${r.level}` : ''}{!compact && <span className="ml-auto">{t(`rw.st.${r.status}`)}</span>}
            </div>
          );
        })}
      </div>
      {!compact && <p className="mt-2 text-[11px] text-slate-500">{match.notice}</p>}
    </div>
  );
}

// The candidate's workplace profile on the recruiter's candidate report
export function WorkplacePanel({ profile, match }) {
  const { t } = useI18n();
  const wp = profile?.workplace;
  const gen = profile?.general;
  const div = profile?.divergence;
  return (
    <div className="card p-6">
      <h2 className="text-md font-bold text-gray-900 flex items-center mb-2"><Briefcase className="w-4 h-4 mr-2 text-sky-600" />{t('rw.profileTitle')}</h2>
      {wp ? (
        <>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">{t('wp.general')}</div><div className="font-bold">{gen ? `CEFR ${gen.level}` : '—'}</div></div>
            <div className="rounded-xl bg-sky-50 p-3"><div className="text-xs text-sky-700">{t('wp.workplace')}</div><div className="font-bold">CEFR {wp.level} · {wp.sessions}×</div></div>
          </div>
          {div !== null && div !== undefined && (
            <p className="mt-2 text-xs text-slate-500">{t('rw.divergence', { diff: t(div > 0 ? 'rw.divAbove' : div < 0 ? 'rw.divBelow' : 'rw.divSame') })}</p>
          )}
          <ul className="mt-4 space-y-1.5">
            {(profile.competencies || []).map((c) => (
              <li key={c.key} className="flex justify-between text-sm"><span className="text-slate-700">{t(`wp.c.${c.key}`)}</span>
                <span className="text-xs text-slate-500">{t('wp.answers', { n: c.answers })} · <b className="text-slate-800">{c.level}</b></span></li>
            ))}
          </ul>
          {profile.delivery?.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {profile.delivery.map((d) => <span key={d.name} className={`rounded-md px-2 py-0.5 text-xs ${d.status === 'good' ? 'bg-emerald-50 text-emerald-700' : d.status === 'focus' ? 'bg-red-50 text-red-700' : 'bg-amber-50 text-amber-700'}`}>{t(`coach.dim.${d.name}`)}</span>)}
            </div>
          )}
        </>
      ) : <p className="text-sm text-slate-500">{t('rw.noWorkplace')}</p>}
      <CompetencyMatch match={match} />
    </div>
  );
}

// Send a role-specific screening task to this candidate
export function ScreeningForm({ candidateId, role, requiredLevel, competencies: initial }) {
  const { t } = useI18n();
  const [form, setForm] = useState({ role_title: role || '', job_description: '', message: '',
    required_level: requiredLevel || 'B2', competencies: initial || [] });
  const [state, setState] = useState({ busy: false, msg: '', error: '' });
  const send = async (e) => {
    e.preventDefault();
    setState({ busy: true, msg: '', error: '' });
    try {
      await createScreening({ ...form, candidate_id: candidateId });
      setState({ busy: false, msg: t('rw.sent'), error: '' });
    } catch (err) {
      setState({ busy: false, msg: '', error: err.response?.data?.error || 'Could not send the task.' });
    }
  };
  return (
    <form onSubmit={send} className="card p-6 space-y-4">
      <div>
        <h2 className="text-md font-bold text-gray-900 flex items-center"><Send className="w-4 h-4 mr-2 text-violet-600" />{t('rw.sendTitle')}</h2>
        <p className="mt-1 text-xs text-slate-500">{t('rw.sendText')}</p>
      </div>
      <div className="grid sm:grid-cols-[1fr_auto] gap-3">
        <div><label className="label">{t('rw.role')}</label>
          <input className="input" required maxLength={120} value={form.role_title} onChange={(e) => setForm({ ...form, role_title: e.target.value })} /></div>
        <div><label className="label">CEFR</label>
          <select className="input" value={form.required_level} onChange={(e) => setForm({ ...form, required_level: e.target.value })}>
            {LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
          </select></div>
      </div>
      <div><label className="label">{t('rw.jd')}</label>
        <textarea className="input min-h-[90px]" maxLength={2000} value={form.job_description} onChange={(e) => setForm({ ...form, job_description: e.target.value })} /></div>
      <CompetencyPicker value={form.competencies} onChange={(c) => setForm({ ...form, competencies: c })} />
      <div><label className="label">{t('rw.message')}</label>
        <input className="input" maxLength={500} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} /></div>
      {state.error && <p className="text-sm text-red-600">{state.error}</p>}
      {state.msg && <p className="text-sm text-emerald-700">{state.msg}</p>}
      <button disabled={state.busy || !form.role_title.trim()} className="btn-primary w-full">{state.busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}{t('rw.send')}</button>
    </form>
  );
}

// The recruiter's screening tasks and their results
/** After reviewing a completed task: does the profile match the role? The candidate is told by e-mail. */
function ScreeningDecision({ s, onDone }) {
  const [note, setNote] = useState(s.decision_note || '');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [editing, setEditing] = useState(!s.decision);
  const decide = async (decision) => {
    setBusy(decision); setError('');
    try { await decideScreening(s.id, decision, note); setEditing(false); onDone(); }
    catch (e) { setError(e.response?.data?.error || 'Could not save the decision.'); }
    setBusy('');
  };
  if (!editing) {
    return (
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white p-3 text-sm">
        <span className="flex items-center gap-2">
          <span className={s.decision === 'matched' ? 'badge-green' : 'badge-gray'}>{s.decision === 'matched' ? 'Matched to the role' : 'Not matched'}</span>
          <span className="text-xs text-slate-500">Decided {fmtDate(s.decided_at)} · the candidate was told by e-mail</span>
        </span>
        <button onClick={() => setEditing(true)} className="btn-ghost btn-sm">Change</button>
      </div>
    );
  }
  return (
    <div className="mt-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
      <div className="text-sm font-semibold text-slate-900">Your decision</div>
      <p className="text-xs text-slate-500">Does this candidate's spoken English match the role? The candidate is told in Linguify and by e-mail, with your note if you add one.</p>
      <textarea rows={2} maxLength={1000} className="input resize-y bg-white text-sm" placeholder="Note to the candidate (optional), for example the next step"
        value={note} onChange={(e) => setNote(e.target.value)} />
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <button disabled={!!busy} onClick={() => decide('matched')} className="btn-success btn-sm">{busy === 'matched' ? <Loader2 size={14} className="animate-spin" /> : <ThumbsUp size={14} />}Matches the role</button>
        <button disabled={!!busy} onClick={() => decide('not_matched')} className="btn-secondary btn-sm">{busy === 'not_matched' ? <Loader2 size={14} className="animate-spin" /> : <ThumbsDown size={14} />}Does not match</button>
        {s.decision && <button onClick={() => setEditing(false)} className="btn-ghost btn-sm">Cancel</button>}
      </div>
    </div>
  );
}

export function RecruiterScreenings() {
  const { t } = useI18n();
  const [items, setItems] = useState(null);
  const [open, setOpen] = useState(null);
  const load = () => fetchScreenings().then((r) => setItems(r.data.screenings || [])).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  useLiveRefresh(load);
  if (items === null) return null;
  return (
    <div>
      <h2 className="section-title mb-3">{t('rw.screenings')}</h2>
      {items.length === 0 ? <div className="card p-6 text-sm text-slate-500">{t('rw.none')}</div> : (
        <div className="space-y-3">
          {items.map((s) => (
            <div key={s.id} className="card p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="font-semibold text-slate-900">{s.role_title} · CEFR {s.required_level || '—'}</div>
                  <div className="text-xs text-slate-500">{s.candidate_name} · {s.candidate_email} · {fmtDate(s.created_at)}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`badge-${s.status === 'completed' ? 'green' : s.status === 'invited' || s.status === 'started' ? 'brand' : 'gray'}`}>{t(`scr.st.${s.status}`)}</span>
                  {s.status === 'invited' && <button onClick={async () => { try { await cancelScreening(s.id); } finally { load(); } }} className="btn-ghost btn-sm">{t('rw.withdraw')}</button>}
                  {s.result && <button onClick={() => setOpen(open === s.id ? null : s.id)} className="btn-secondary btn-sm">{t('rw.answers')}<ChevronDown size={14} /></button>}
                </div>
              </div>
              {s.result && (
                <div className="mt-3 text-sm">
                  <span className="font-semibold">{t('rw.level')}: CEFR {s.result.level}</span> <span className="text-slate-500">({s.result.score})</span>
                  <CompetencyMatch match={s.competency_match} compact />
                  <ScreeningDecision s={s} onDone={load} />
                  {open === s.id && (
                    <div className="mt-4 space-y-3">
                      {s.result.parts.map((p) => (
                        <div key={p.part} className="rounded-xl bg-slate-50 p-3" lang="en">
                          <div className="text-xs font-semibold text-slate-500">{p.part.replace('_', ' ')} · CEFR {p.level} ({p.score})</div>
                          <div className="mt-1 text-xs text-slate-700 whitespace-pre-line">{p.question}</div>
                          <p className="mt-2 text-slate-800">{p.transcript}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
