import React, { useEffect, useState } from 'react';
import {
  Link2, Copy, Check, Eye, XCircle, Plus, BadgeCheck, Linkedin, Inbox, Flag, Megaphone, ExternalLink, Loader2, Send,
} from 'lucide-react';
import { useI18n } from '../../i18n';
import { CardTitle } from './LearnerInsights';
import { fetchShares, createShare, updateShare, revokeShare, fetchShareViews } from '../../api/auth';
import { fetchCredentials, issueCredential, revokeCredential } from '../../api/learning';
import {
  fetchInvitations, respondInvitation, reportRecruiter, fetchOpportunities, signalInterest, withdrawInterest,
} from '../../api/portal';
import Dialog from '../../components/Dialog';
import { DecisionBadge, DecisionRows, RecruiterLine } from '../portal/Decision';
import usePublicUrl from '../../utils/publicUrl';

const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : '');
const errText = (e, fallback) => e?.response?.data?.error || fallback;
const SCOPE = [['show_name', 'share.showName'], ['show_workplace', 'share.showWorkplace'],
               ['show_criteria', 'share.showCriteria'], ['show_sessions', 'share.showSessions']];

function CopyButton({ text }) {
  const { t } = useI18n();
  const [done, setDone] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); } catch { /* blocked */ }
  };
  return <button type="button" onClick={copy} className="btn-secondary btn-sm shrink-0" title={t('share.copy')}>{done ? <Check size={15} /> : <Copy size={15} />}</button>;
}

function ShareRow({ grant, onChanged }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [views, setViews] = useState(null);
  const site = usePublicUrl();
  const url = `${(site.public_url || window.location.origin).replace(/\/$/, '')}${grant.path}`;
  const active = grant.status === 'active';
  const toggleViews = async () => {
    setOpen((o) => !o);
    if (!views) { try { setViews((await fetchShareViews(grant.id)).data.views); } catch { setViews([]); } }
  };
  const setScope = async (k, v) => { try { await updateShare(grant.id, { settings: { ...grant.settings, [k]: v } }); } finally { onChanged(); } };
  return (
    <li className={`rounded-xl border p-3 text-sm ${active ? 'border-slate-200' : 'border-slate-100 opacity-60'}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="font-semibold text-slate-900">{grant.primary ? t('shares.cv') : grant.label}</div>
          <div className="text-xs text-slate-500">
            {t(`shares.purpose.${grant.purpose}`)} · {active ? (grant.expires_at ? t('shares.until', { date: fmtDate(grant.expires_at) }) : t('shares.noEnd')) : t(`shares.st.${grant.status}`)}
            {' · '}{t('shares.views', { n: grant.views })}
          </div>
        </div>
        {active && <button onClick={async () => { if (window.confirm(t('shares.confirmRevoke'))) { await revokeShare(grant.id); onChanged(); } }} className="btn-ghost btn-sm text-red-600"><XCircle size={14} />{t('shares.revoke')}</button>}
      </div>
      {active && (
        <>
          <div className="mt-2 flex gap-2"><input readOnly value={url} className="input !py-1.5 text-xs" onFocus={(e) => e.target.select()} /><CopyButton text={url} /></div>
          <div className="mt-2 grid gap-1 sm:grid-cols-2">
            {SCOPE.map(([k, key]) => (
              <label key={k} className="flex items-center gap-2 text-xs text-slate-700">
                <input type="checkbox" className="h-3.5 w-3.5" checked={!!grant.settings[k]} onChange={(e) => setScope(k, e.target.checked)} />{t(key)}
              </label>
            ))}
          </div>
        </>
      )}
      <button onClick={toggleViews} className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-brand-700"><Eye size={13} />{t('shares.whoViewed')}</button>
      {open && (
        <ul className="mt-2 space-y-1 text-xs text-slate-600">
          {views === null ? <li>…</li> : views.length === 0 ? <li>{t('shares.noViews')}</li> : views.slice(0, 20).map((v, i) => (
            <li key={i} className="flex justify-between gap-2">
              <span>{v.signed_in ? `${v.viewer}${v.organisation ? ` (${v.organisation}${v.organisation_verified ? ' ✓' : ''})` : ''}` : t('shares.anonymous')} · {t(`shares.what.${v.what}`)}</span>
              <span className="text-slate-400">{new Date(v.viewed_at).toLocaleString()}</span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

/** Purpose-bound shares: the CV / LinkedIn link and one link per application, each with its scope, end and log. */
export function SharesCard() {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [form, setForm] = useState(null);
  const [error, setError] = useState('');
  const load = () => fetchShares().then((r) => setData(r.data)).catch((e) => setData(e.response?.status === 403 ? { blocked: true } : null));
  useEffect(() => { load(); }, []);
  if (!data || data.blocked) return null;
  // the permanent profile link lives in the career profile card; this card lists the links made for applications
  const grants = (data.grants || []).filter((g) => !g.primary);
  const create = async (e) => {
    e.preventDefault();
    setError('');
    try { await createShare(form); setForm(null); load(); } catch (err) { setError(errText(err, t('shares.failed'))); }
  };
  return (
    <div className="card card-pad">
      <CardTitle icon={Link2} subtitle={t('site.appLinksText')}>{t('site.appLinks')}</CardTitle>
      <div className="flex flex-wrap gap-2">
        <button onClick={() => setForm({ purpose: 'application', audience: '', days: data.application_days?.default || 30 })} className="btn-primary btn-sm"><Plus size={14} />{t('shares.newApplication')}</button>
      </div>
      {form && (
        <form onSubmit={create} className="mt-3 space-y-2 rounded-xl bg-slate-50 p-3">
          <label className="label" htmlFor="sh-aud">{t('shares.audience')}</label>
          <input id="sh-aud" className="input" required maxLength={120} value={form.audience} onChange={(e) => setForm({ ...form, audience: e.target.value })} placeholder="e.g. ABC Bank" />
          <label className="label" htmlFor="sh-days">{t('shares.days')}</label>
          <input id="sh-days" type="number" className="input" min={data.application_days?.min || 1} max={data.application_days?.max || 180} value={form.days} onChange={(e) => setForm({ ...form, days: e.target.value })} />
          <p className="text-xs text-slate-500">{t('shares.applicationNote')}</p>
          <div className="flex gap-2"><button type="button" onClick={() => setForm(null)} className="btn-secondary btn-sm flex-1">{t('common.cancel')}</button><button className="btn-primary btn-sm flex-1">{t('shares.create')}</button></div>
        </form>
      )}
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      {grants.length > 0 && (
        <ul className="mt-4 space-y-2 max-h-[28rem] overflow-y-auto pr-1">
          {grants.map((g) => <ShareRow key={g.id} grant={g} onChanged={load} />)}
        </ul>
      )}
    </div>
  );
}

// LinkedIn refuses a credential URL that is not a public web address (127.0.0.1, 192.168.x.x): then the
// credential is added with its ID only, and the address can be added on LinkedIn once Linguify has a public one
const linkedinUrl = (c, name, isPublic) => {
  const issued = new Date(c.issued_at);
  const ends = c.expires_at ? new Date(c.expires_at) : null;
  const p = new URLSearchParams({ startTask: 'CERTIFICATION_NAME', name, organizationName: 'Linguify',
    issueYear: issued.getFullYear(), issueMonth: issued.getMonth() + 1, certId: c.code });
  if (isPublic) p.set('certUrl', c.verify_url);
  if (ends) { p.set('expirationYear', ends.getFullYear()); p.set('expirationMonth', ends.getMonth() + 1); }
  return `https://www.linkedin.com/profile/add?${p.toString()}`;
};

/** Signed credentials: a code and a page anyone can check; added to LinkedIn under Licenses & certifications. */
export function CredentialsCard({ hasHistory }) {
  const { t } = useI18n();
  const site = usePublicUrl();
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const load = () => fetchCredentials().then((r) => setItems(r.data.credentials || [])).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  if (items === null || !hasHistory) return null;
  const profile = items.filter((c) => c.kind === 'profile');
  const documents = items.length - profile.length;
  const issue = async (name) => {
    setBusy(true); setError('');
    try { await issueCredential({ name }); load(); } catch (e) { setError(errText(e, t('cred.failed'))); }
    setBusy(false);
  };
  const certName = (c) => `Spoken English: CEFR ${c.summary?.workplace?.level || c.summary?.general?.level || ''}${c.summary?.workplace ? ' (workplace)' : ''}`.trim();
  return (
    <div className="card card-pad">
      <CardTitle icon={BadgeCheck} subtitle={t('cred.text')}>{t('cred.title')}</CardTitle>
      <div className="flex flex-wrap gap-2">
        <button disabled={busy} onClick={() => issue('full')} className="btn-primary btn-sm flex-1">{busy ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}{t('cred.issue')}</button>
        <button disabled={busy} onClick={() => issue('initials')} className="btn-secondary btn-sm flex-1">{t('cred.issueInitials')}</button>
      </div>
      {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      <ul className="mt-4 space-y-2">
        {profile.slice(0, 6).map((c) => (
          <li key={c.code} className={`rounded-xl border p-3 text-sm ${c.status === 'valid' ? 'border-slate-200' : 'border-slate-100 opacity-60'}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono font-semibold text-slate-900">{c.code}</span>
              <span className={c.status === 'valid' ? 'badge-green' : 'badge-gray'}>{t(`cred.st.${c.status}`)}</span>
            </div>
            <div className="mt-1 text-xs text-slate-500">{certName(c)} · {t('cred.issued', { date: fmtDate(c.issued_at) })} · {t('cred.until', { date: fmtDate(c.expires_at) })}</div>
            {c.status === 'valid' && (
              <div className="mt-2 flex flex-wrap gap-2">
                <a href={c.verify_path} target="_blank" rel="noopener noreferrer" className="btn-secondary btn-sm"><ExternalLink size={13} />{t('cred.open')}</a>
                <CopyButton text={c.verify_url} />
                <a href={linkedinUrl(c, certName(c), site.public)} target="_blank" rel="noopener noreferrer" className="btn-sm btn bg-[#0a66c2] text-white hover:bg-[#004182]"><Linkedin size={13} />{t('cred.linkedin')}</a>
                <button onClick={async () => { if (window.confirm(t('cred.confirmRevoke'))) { await revokeCredential(c.code); load(); } }} className="btn-ghost btn-sm text-red-600">{t('cred.revoke')}</button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {documents > 0 && <p className="mt-3 text-xs text-slate-400">{t('cred.documents', { n: documents })}</p>}
    </div>
  );
}

/** Report a recruiter (scam, harassment, misleading offer). */
export function ReportButton({ recruiterId, refId, onDone }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ reason: 'scam', detail: '' });
  const [msg, setMsg] = useState('');
  const send = async (e) => {
    e.preventDefault();
    try { const r = await reportRecruiter({ recruiter_id: recruiterId, ref: refId, ...form }); setMsg(r.data.message); setOpen(false); onDone?.(); }
    catch (err) { setMsg(errText(err, t('report.failed'))); }
  };
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-red-600"><Flag size={12} />{t('report.button')}</button>
      {msg && <span className="ml-2 text-xs text-slate-500">{msg}</span>}
      <Dialog open={open} onClose={() => setOpen(false)} title={t('report.title')} icon={Flag} subtitle={t('report.text')} width="max-w-md">
        <form onSubmit={send} className="space-y-3">
          <select className="input" aria-label={t('report.title')} value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })}>
            {['scam', 'harassment', 'misleading', 'other'].map((r) => <option key={r} value={r}>{t(`report.r.${r}`)}</option>)}
          </select>
          <textarea className="input min-h-[80px]" maxLength={1000} value={form.detail} onChange={(e) => setForm({ ...form, detail: e.target.value })} placeholder={t('report.detail')} aria-label={t('report.detail')} />
          <div className="flex gap-2"><button type="button" onClick={() => setOpen(false)} className="btn-secondary flex-1">{t('common.cancel')}</button><button className="btn-danger flex-1">{t('report.send')}</button></div>
        </form>
      </Dialog>
    </>
  );
}

/** Structured requests from recruiters: see the full reports, or the contact details. Nothing is shared before
 *  the learner accepts; every request shows the organisation and whether it is verified. */
export function RecruiterRequests() {
  const { t } = useI18n();
  const [items, setItems] = useState([]);
  const load = () => fetchInvitations().then((r) => setItems(r.data.invitations || [])).catch(() => setItems([]));
  useEffect(() => { load(); }, []);
  if (!items.length) return null;
  const respond = async (id, accept) => { try { await respondInvitation(id, accept); } finally { load(); } };
  return (
    <div className="card card-pad">
      <CardTitle icon={Inbox} color="text-violet-600">{t('inv.title')}</CardTitle>
      <p className="-mt-2 mb-4 text-sm text-slate-500">{t('inv.text')}</p>
      <ul className="space-y-3">
        {items.map((i) => (
          <li key={i.id} className="rounded-xl border border-slate-200 p-3 text-sm">
            <RecruiterLine recruiter={i.recruiter} />
            <p className="mt-2 font-medium text-slate-800">{t(`inv.kind.${i.kind}`)}{i.role_title ? ` · ${i.role_title}` : ''}</p>
            {i.message && <p className="mt-1 text-slate-600" lang="en">“{i.message}”</p>}
            {!i.recruiter?.verified && <p className="mt-2 rounded-lg bg-amber-50 p-2 text-xs text-amber-800">{t('trust.caution')}</p>}
            {i.status === 'pending' ? (
              <div className="mt-3 flex gap-2">
                <button onClick={() => respond(i.id, false)} className="btn-secondary btn-sm flex-1">{t('inv.decline')}</button>
                <button onClick={() => respond(i.id, true)} className="btn-primary btn-sm flex-1">{t(`inv.accept.${i.kind}`)}</button>
              </div>
            ) : <p className="mt-2"><span className={i.status === 'accepted' ? 'badge-green' : 'badge-gray'}>{t(`inv.st.${i.status}`)}</span></p>}
            <div className="mt-2"><ReportButton recruiterId={i.recruiter_id} refId={i.id} onDone={load} /></div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Requirement cards of verified organisations whose English requirement the learner meets or nearly meets. The
 *  learner answers with an interest signal (a few a month), which lets that recruiter assess their evidence. */
export function Opportunities() {
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [msg, setMsg] = useState('');
  const load = () => fetchOpportunities().then((r) => setData(r.data)).catch(() => setData(null));
  useEffect(() => { load(); }, []);
  if (!data || !data.allowed) return null;
  const act = async (card) => {
    setMsg('');
    try { if (card.interested) await withdrawInterest(card.id); else await signalInterest(card.id); }
    catch (e) { setMsg(errText(e, t('opp.failed'))); }
    load();
  };
  return (
    <div className="card card-pad">
      <CardTitle icon={Megaphone} color="text-rose-600" right={data.opted_in ? <span className="text-xs text-slate-500">{t('opp.left', { n: data.signals_left, total: data.signals_per_month })}</span> : null}>{t('opp.title')}</CardTitle>
      {!data.opted_in ? <p className="text-sm text-slate-500">{t('opp.optIn')}</p> : data.cards.length === 0 ? <p className="text-sm text-slate-500">{t('opp.none')}</p> : (
        <ul className="space-y-3">
          {data.cards.map((c) => (
            <li key={c.id} className="rounded-xl border border-slate-200 p-3 text-sm">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-slate-900">{c.role_title}</div>
                  <div className="text-xs text-slate-500">{[c.location, c.closes_at && t('opp.closes', { date: fmtDate(c.closes_at) })].filter(Boolean).join(' · ')}</div>
                </div>
                <DecisionBadge status={c.decision.overall} />
              </div>
              <div className="mt-2"><RecruiterLine recruiter={c.recruiter} /></div>
              <div className="mt-2"><DecisionRows decision={c.decision} compact /></div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {c.job_url && <a href={c.job_url} target="_blank" rel="noopener noreferrer nofollow" className="btn-secondary btn-sm"><ExternalLink size={13} />{t('opp.jobPost')}</a>}
                <button onClick={() => act(c)} className={c.interested ? 'btn-secondary btn-sm' : 'btn-primary btn-sm'}>
                  <Send size={13} />{c.interested ? t('opp.withdraw') : t('opp.interested')}
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {msg && <p className="mt-2 text-xs text-red-600">{msg}</p>}
      <p className="mt-3 text-[11px] text-slate-400">{t('opp.note')}</p>
    </div>
  );
}
