import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ShieldCheck, ShieldAlert, Building2, ListChecks, Users, Globe2, Send, Plus, Trash2, Loader2, ExternalLink,
  FileText, Mail, ChevronDown, ChevronUp, Info, BarChart3, Briefcase,
} from 'lucide-react';
import { useI18n } from '../../i18n';
import { getOrganisation, saveOrganisation } from '../../api/auth';
import {
  fetchRecruiterStatus, fetchDescriptors, fetchRequirements, saveRequirement, deleteRequirement, fetchImpact,
  addApplicants, fetchApplicants, updateApplication, screenBatch, fetchPool, sendInvitation, fetchSentInvitations,
  withdrawInvitation, fetchJobCatalogue,
} from '../../api/portal';
import { DecisionBadge, DecisionRows } from './Decision';
import { RecruiterScreenings } from './RecruiterWorkplace';
import useLiveRefresh from '../../utils/live';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DECISIONS = ['meets', 'borderline', 'incomplete', 'below'];
const errText = (e, f) => e?.response?.data?.error || f;
const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : '');

function Counts({ counts, value, onChange }) {
  const { t } = useI18n();
  if (!counts) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {onChange && <button onClick={() => onChange('')} className={`rounded-full px-3 py-1 text-xs font-semibold ring-1 ${!value ? 'bg-slate-900 text-white ring-slate-900' : 'bg-white text-slate-600 ring-slate-200'}`}>All {counts.total ?? ''}</button>}
      {DECISIONS.map((d) => (
        <button key={d} disabled={!onChange} onClick={() => onChange?.(d)} className={`rounded-full ${value === d ? 'ring-2 ring-slate-900' : ''}`}>
          <span className="pointer-events-none"><DecisionBadge status={d} /></span>
          <span className="ml-1 text-xs font-bold text-slate-700">{counts[d] ?? 0}</span>
        </button>
      ))}
      {counts.ended > 0 && <span className="text-xs text-slate-400">{counts.ended} ended</span>}
      <span className="sr-only">{t('dec.meets')}</span>
    </div>
  );
}

// --- organisation ------------------------------------------------------------------------------------------------

export function OrganisationPanel({ status, onSaved }) {
  const [org, setOrg] = useState(null);
  const [form, setForm] = useState({ name: '', website: '', registration: '' });
  const [msg, setMsg] = useState('');
  useEffect(() => {
    getOrganisation().then((r) => {
      const o = r.data.organisation || {};
      setOrg(o);
      setForm({ name: o.name || '', website: o.website || '', registration: o.registration || '' });
    }).catch(() => setOrg({}));
  }, []);
  if (!org) return null;
  const save = async (e) => {
    e.preventDefault();
    setMsg('');
    try { await saveOrganisation(form); setMsg('Saved. An administrator will verify these details.'); onSaved(); }
    catch (err) { setMsg(errText(err, 'Could not save.')); }
  };
  return (
    <div className="card p-6">
      <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900"><Building2 size={19} className="text-brand-600" />Organization</h2>
      <p className="mt-1 text-sm text-slate-500">Learners see your organization and whether it is verified on every request you send. An administrator checks the business registration number and website, and whether your work e-mail is on the organization's domain.</p>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {org.verified ? <span className="badge-green"><ShieldCheck size={13} /> Verified {fmtDate(org.verified_at)}</span>
          : org.submitted ? <span className="badge-amber">Waiting for verification</span> : <span className="badge-gray">Not submitted</span>}
        <span className={org.domain_match ? 'badge-green' : 'badge-gray'}>{org.domain_match ? 'E-mail on the organization domain' : 'E-mail not on the organization domain'}</span>
        {!org.work_email && <span className="badge-amber">Free mailbox address</span>}
      </div>
      <form onSubmit={save} className="mt-4 grid gap-3 sm:grid-cols-3">
        <input className="input" placeholder="Organization name" required maxLength={120} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <input className="input" placeholder="https://www.company.lk" required maxLength={200} value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} />
        <input className="input" placeholder="Business registration no." required maxLength={60} value={form.registration} onChange={(e) => setForm({ ...form, registration: e.target.value })} />
        <div className="sm:col-span-3 flex items-center gap-3">
          <button className="btn-primary btn-sm">Save details</button>
          <span className="text-xs text-slate-500">{msg || (org.verified ? 'Changing the details asks for a new verification.' : '')}</span>
        </div>
      </form>
      {status && <p className="mt-3 text-xs text-slate-500">Today: {status.invites_today} of {status.invites_per_day} invitations · open learner reports: {status.open_reports}</p>}
    </div>
  );
}

// --- requirement builder -----------------------------------------------------------------------------------------

/** Category, role and seniority from Linguify's job catalogue: the same roles and levels learners see. */
function useCatalogue() {
  const [data, setData] = useState(null);
  useEffect(() => { fetchJobCatalogue().then((r) => setData(r.data)).catch(() => setData({ categories: [], roles: [] })); }, []);
  return data;
}

function RequirementBuilder({ editing, verified, onSaved, onCancel }) {
  const { t } = useI18n();
  const catalogue = useCatalogue();
  const [pick, setPick] = useState({ category: '', role: editing?.catalogue_role || '', tier: editing?.catalogue_tier || '' });
  const [role, setRole] = useState(editing?.role_title || '');
  const [cat, setCat] = useState(null);
  const [chosen, setChosen] = useState(editing?.descriptors || []);
  const [overrides, setOverrides] = useState({});
  const [justification, setJustification] = useState(editing?.justification || '');
  const [publish, setPublish] = useState(!!editing?.published);
  const [card, setCard] = useState({ job_url: editing?.job_url || '', location: editing?.location || '', days: 30 });
  const [impact, setImpact] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const roleObj = catalogue?.roles.find((r) => r.id === pick.role);
  const tierObj = roleObj?.tiers.find((x) => x.id === pick.tier);
  // an edited requirement opens on its category
  useEffect(() => { if (roleObj && !pick.category) setPick((p) => ({ ...p, category: roleObj.category })); }, [roleObj]);
  const choose = (changes) => {
    const next = { ...pick, ...changes };
    if ('category' in changes) { next.role = ''; next.tier = ''; }
    if ('role' in changes) next.tier = '';
    setPick(next);
    const r = catalogue?.roles.find((x) => x.id === next.role);
    const tr = r?.tiers.find((x) => x.id === next.tier);
    if (tr) setRole(tr.title);
  };
  useEffect(() => {
    if (!tierObj) { setCat(null); return; }
    fetchDescriptors(role.trim(), pick.role, pick.tier).then((r) => setCat(r.data)).catch(() => {});
  }, [pick.role, pick.tier]);

  // without chosen statements yet, an edited older requirement keeps its levels as overrides
  useEffect(() => { if (editing && !editing.descriptors?.length) setOverrides(editing.scale_levels || {}); }, [editing]);

  const levels = useMemo(() => {
    const out = {};
    (cat?.descriptors || []).filter((d) => chosen.includes(d.id)).forEach((d) => {
      if (!out[d.scale] || LEVELS.indexOf(d.level) > LEVELS.indexOf(out[d.scale])) out[d.scale] = d.level;
    });
    Object.entries(overrides).forEach(([s, l]) => { if (l === 'none') delete out[s]; else if (l) out[s] = l; });
    return out;
  }, [cat, chosen, overrides]);
  const ref = cat?.recommendation?.level || 'B2';
  const high = Object.entries(levels).filter(([, l]) => LEVELS.indexOf(l) > LEVELS.indexOf(ref) + 1).map(([s]) => s);
  const byScale = useMemo(() => {
    const g = {};
    (cat?.descriptors || []).forEach((d) => { (g[d.scale] = g[d.scale] || []).push(d); });
    return g;
  }, [cat]);

  const body = () => ({ id: editing?.id, role_title: role.trim(), catalogue_role: pick.role, catalogue_tier: pick.tier,
    descriptors: chosen, scale_levels: overrides, justification, publish, ...(publish ? card : {}) });
  const preview = async () => {
    setImpact(null);
    try { setImpact((await fetchImpact({ ...body(), requirement_id: editing?.id })).data); } catch (e) { setError(errText(e, 'Could not compute the impact.')); }
  };
  const save = async () => {
    setBusy(true); setError('');
    try { await saveRequirement(body()); onSaved(); } catch (e) { setError(errText(e, 'Could not save.')); }
    setBusy(false);
  };
  const ImpactLine = ({ label, data }) => data ? (
    <div className="rounded-xl bg-slate-50 p-3">
      <div className="mb-2 text-xs font-semibold text-slate-600">{label} ({data.total})</div>
      <Counts counts={data} />
    </div>
  ) : null;

  return (
    <div className="card p-6 space-y-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900"><ListChecks size={19} className="text-brand-600" />{editing ? 'Edit requirement' : 'New role requirement'}</h2>
        <button onClick={onCancel} className="btn-ghost btn-sm">Close</button>
      </div>
      <div>
        <p className="mb-3 text-sm text-slate-600">Choose the role from Linguify's job catalogue: the same roles, seniority levels and English levels that learners see on their dashboards, so the candidates you find are matched on the same terms.</p>
        <div className="grid gap-3 md:grid-cols-3">
          <div>
            <label className="label" htmlFor="rb-cat">Job category</label>
            <select id="rb-cat" className="input" value={pick.category} onChange={(e) => choose({ category: e.target.value })}>
              <option value="">Choose…</option>
              {(catalogue?.categories || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="rb-roleid">Role</label>
            <select id="rb-roleid" className="input" value={pick.role} disabled={!pick.category} onChange={(e) => choose({ role: e.target.value })}>
              <option value="">Choose…</option>
              {(catalogue?.roles || []).filter((r) => r.category === pick.category).map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="rb-tier">Seniority</label>
            <select id="rb-tier" className="input" value={pick.tier} disabled={!roleObj} onChange={(e) => choose({ tier: e.target.value })}>
              <option value="">Choose…</option>
              {(roleObj?.tiers || []).map((x) => <option key={x.id} value={x.id}>{x.title} · CEFR {x.level}</option>)}
            </select>
          </div>
        </div>
        {roleObj && <p className="mt-2 text-xs text-slate-500">English use in this role: {roleObj.english_use}</p>}
        {tierObj && (
          <div className="mt-3">
            <label className="label" htmlFor="rb-role">Title shown on your requirement (you may adjust it)</label>
            <input id="rb-role" className="input" maxLength={100} value={role} onChange={(e) => setRole(e.target.value)} />
          </div>
        )}
        {editing && !editing.catalogue_role && <p className="mt-2 text-xs text-amber-700">This requirement was made before the catalogue ("{editing.role_title}"). Choose its category, role and seniority to match it with learners' job suggestions.</p>}
        {cat?.recommendation && tierObj && (
          <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-4" title={cat.recommendation.attribution || ''}>
            <div className="flex flex-wrap items-center gap-3">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white text-brand-600 shadow-sm"><Briefcase size={21} /></span>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">{cat.recommendation.field || 'Job category'}</div>
                <div className="text-lg font-semibold leading-snug text-slate-900">{cat.recommendation.occupation || role}</div>
              </div>
              <div className="text-right">
                <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Reference level</div>
                <div className="text-2xl font-bold text-brand-700">CEFR {ref}</div>
              </div>
            </div>
            {cat.recommendation.source === 'onet' && cat.recommendation.ocdi != null && (
              <p className="mt-3 text-sm text-slate-700">Speaking demand of this job: <b>{cat.recommendation.ocdi}</b> / 100</p>
            )}
            <p className="mt-1 text-sm text-slate-600">Choose what the job really needs below; you may go above or below the reference level.</p>
          </div>
        )}
      </div>

      <div>
        <div className="label">What must the person be able to do in English?</div>
        <p className="mb-3 text-xs text-slate-500">Each statement belongs to a CEFR workplace speaking scale and level. The role then needs, on each scale, the highest level you chose.</p>
        <div className="grid gap-3 md:grid-cols-2">
          {Object.entries(byScale).map(([scale, items]) => (
            <fieldset key={scale} className="rounded-xl border border-slate-200 p-3">
              <legend className="px-1 text-sm font-semibold text-slate-800">{t(`wp.c.${scale}`)}</legend>
              {items.map((d) => (
                <label key={d.id} className="mt-2 flex items-start gap-2 text-[15px] leading-snug text-slate-700">
                  <input type="checkbox" className="mt-1 h-4 w-4" checked={chosen.includes(d.id)}
                    onChange={(e) => setChosen(e.target.checked ? [...chosen, d.id] : chosen.filter((x) => x !== d.id))} />
                  <span><span className="mr-1.5 rounded bg-brand-50 px-1.5 text-xs font-bold text-brand-700">{d.level}</span>{d.text}</span>
                </label>
              ))}
            </fieldset>
          ))}
        </div>
      </div>

      <div>
        <div className="label">Requirement per scale</div>
        <div className="flex flex-wrap gap-2">
          {Object.keys(byScale).map((s) => (
            <label key={s} className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-sm ${high.includes(s) ? 'border-amber-300 bg-amber-50' : levels[s] ? 'border-brand-200 bg-brand-50' : 'border-slate-200'}`}>
              {t(`wp.c.${s}`)}
              <select className="rounded border-slate-200 py-1 text-sm font-semibold" value={overrides[s] || levels[s] || 'none'}
                onChange={(e) => setOverrides({ ...overrides, [s]: e.target.value })}>
                <option value="none">—</option>
                {LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
              </select>
            </label>
          ))}
        </div>
        {high.length > 0 && (
          <div className="mt-3">
            <label className="label" htmlFor="rb-just">Why does the job need this? (job-relatedness note)</label>
            <textarea id="rb-just" className="input min-h-[70px]" maxLength={1000} value={justification} onChange={(e) => setJustification(e.target.value)}
              placeholder="e.g. The role presents proposals to senior clients in English every week." />
            <p className="mt-1 text-xs text-amber-700">Set more than one level above the reference level for this role. An English requirement must be related to the job; a note is kept with the requirement.</p>
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2 text-sm font-semibold text-slate-800"><BarChart3 size={16} />Impact before saving</span>
          <button type="button" onClick={preview} disabled={!Object.keys(levels).length} className="btn-secondary btn-sm">Show impact</button>
        </div>
        <p className="mt-1 text-xs text-slate-500">How many of your applicants{verified ? ', and of the learners open to recruiters,' : ''} would meet this requirement, be borderline (a retest decides) or fall below it.</p>
        {impact && <div className="mt-3 grid gap-3 md:grid-cols-2"><ImpactLine label="Your applicants" data={impact.applicants} /><ImpactLine label="Learners open to recruiters" data={impact.pool} /></div>}
      </div>

      <div className="rounded-xl border border-slate-200 p-4">
        <label className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <input type="checkbox" className="h-4 w-4" disabled={!verified} checked={publish} onChange={(e) => setPublish(e.target.checked)} />
          Publish as a requirement card
        </label>
        <p className="mt-1 text-xs text-slate-500">{verified ? 'Learners who are open to recruiters and meet or nearly meet the requirement see the card, with a link to your real job post, and may answer with interest. Only interested candidates reach you.' : 'Available once your organization is verified.'}</p>
        {publish && (
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <input className="input sm:col-span-2" placeholder="Link to the job post (LinkedIn or your careers page)" maxLength={300} value={card.job_url} onChange={(e) => setCard({ ...card, job_url: e.target.value })} />
            <input className="input" placeholder="Location" maxLength={120} value={card.location} onChange={(e) => setCard({ ...card, location: e.target.value })} />
            <label className="text-xs text-slate-600 sm:col-span-3">Open for <input type="number" min={7} max={90} className="input !inline-block !w-24 !py-1" value={card.days} onChange={(e) => setCard({ ...card, days: e.target.value })} /> days</label>
          </div>
        )}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      <button onClick={save} disabled={busy || !role.trim() || !tierObj || !Object.keys(levels).length} className="btn-primary w-full">
        {busy ? <Loader2 size={16} className="animate-spin" /> : null}Save requirement
      </button>
    </div>
  );
}

function RequirementsTab({ status, onOpen }) {
  const [rows, setRows] = useState(null);
  const [editing, setEditing] = useState(undefined);
  const load = () => fetchRequirements().then((r) => setRows(r.data.requirements || [])).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  if (editing !== undefined) {
    return <RequirementBuilder editing={editing} verified={status?.verified} onCancel={() => setEditing(undefined)} onSaved={() => { setEditing(undefined); load(); }} />;
  }
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-2xl text-sm text-slate-500">Set what English each role needs by choosing what the person must be able to do. Linguify then tells you, for each candidate, whether they meet it, are borderline or are below it, with the measurement uncertainty. It never ranks candidates by English score.</p>
        <button onClick={() => setEditing(null)} className="btn-primary"><Plus size={16} />New requirement</button>
      </div>
      {rows === null ? <div className="card h-24 animate-pulse bg-slate-100" /> : rows.length === 0 ? <div className="card p-6 text-sm text-slate-500">No requirements yet.</div> : (
        <div className="grid gap-4 md:grid-cols-2">
          {rows.map((r) => (
            <div key={r.id} className="card p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-bold text-slate-900">{r.role_title}</div>
                  {r.onet_occupation && <div className="mt-1 flex items-center gap-1.5 text-[15px] font-medium text-slate-700"><Briefcase size={15} className="shrink-0 text-brand-600" />{r.onet_occupation}</div>}
                  <div className="mt-0.5 text-sm text-slate-500">Reference level CEFR {r.recommended_level || '—'}</div>
                </div>
                {r.open ? <span className="badge-green">Card open until {fmtDate(r.closes_at)}</span> : r.published ? <span className="badge-gray">Card closed</span> : null}
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {Object.entries(r.scale_levels || {}).map(([s, l]) => <span key={s} className="badge-brand">{s.replace(/_/g, ' ')} {l}</span>)}
              </div>
              {r.justification && <p className="mt-2 text-xs text-slate-500">Note: {r.justification}</p>}
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <button onClick={() => onOpen(r.id)} className="btn-primary btn-sm"><Users size={14} />Applicants {r.counts?.applicants ?? 0} · interested {r.counts?.interested ?? 0}</button>
                <button onClick={() => setEditing(r)} className="btn-secondary btn-sm">Edit</button>
                <button onClick={async () => { if (window.confirm('Delete this requirement and its applicant list?')) { await deleteRequirement(r.id); load(); } }} className="btn-ghost btn-sm text-red-600"><Trash2 size={14} /></button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// --- applicants -------------------------------------------------------------------------------------------------

export function Requests({ candidateId, requirementId, invitations, contact, canContact, onDone }) {
  const [msg, setMsg] = useState('');
  const ask = async (kind) => {
    setMsg('');
    try { await sendInvitation({ candidate_id: candidateId, kind, requirement_id: requirementId }); setMsg('Request sent.'); onDone(); }
    catch (e) { setMsg(errText(e, 'Could not send the request.')); }
  };
  return (
    <div className="flex flex-wrap items-center gap-2 text-xs">
      {contact ? <span className="badge-green"><Mail size={12} />{contact.name} · {contact.email}</span>
        : invitations?.contact ? <span className="badge-gray">Contact request: {invitations.contact}</span>
          : <button disabled={!canContact} onClick={() => ask('contact')} className="btn-secondary btn-sm"><Mail size={13} />Ask for contact details</button>}
      {invitations?.reports ? <span className="badge-gray">Reports request: {invitations.reports}</span>
        : <button disabled={!canContact} onClick={() => ask('reports')} className="btn-secondary btn-sm"><FileText size={13} />Ask to see full reports</button>}
      {msg && <span className="text-slate-500">{msg}</span>}
    </div>
  );
}

function ApplicantsTab({ requirementId, setRequirementId, status }) {
  const navigate = useNavigate();
  const [reqs, setReqs] = useState([]);
  const [data, setData] = useState(null);
  const [links, setLinks] = useState('');
  const [addMsg, setAddMsg] = useState(null);
  const [filter, setFilter] = useState('');
  const [source, setSource] = useState('');
  const [selected, setSelected] = useState([]);
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { fetchRequirements().then((r) => { setReqs(r.data.requirements || []); if (!requirementId && r.data.requirements?.length) setRequirementId(r.data.requirements[0].id); }).catch(() => {}); }, []);
  const load = () => { if (requirementId) { setData(null); fetchApplicants(requirementId, source || undefined).then((r) => setData(r.data)).catch(() => setData({ items: [] })); } };
  useEffect(() => { load(); setSelected([]); }, [requirementId, source]);

  const add = async () => {
    setBusy(true); setAddMsg(null);
    try { const r = await addApplicants(requirementId, links); setAddMsg(r.data.results); setLinks(''); load(); }
    catch (e) { setAddMsg([{ ok: false, input: '', error: errText(e, 'Could not add.') }]); }
    setBusy(false);
  };
  const screen = async () => {
    setBusy(true);
    try { const r = await screenBatch(requirementId, { candidate_ids: selected }); setAddMsg(r.data.results.map((x) => ({ ...x, input: 'Screening task' }))); setSelected([]); load(); }
    catch (e) { setAddMsg([{ ok: false, input: '', error: errText(e, 'Could not send.') }]); }
    setBusy(false);
  };
  if (!reqs.length) return <div className="card p-6 text-sm text-slate-500">Create a role requirement first.</div>;
  const items = (data?.items || []).filter((i) => !filter || i.decision?.overall === filter);
  const pick = (d) => setSelected((data?.items || []).filter((i) => i.active && ['borderline', 'incomplete'].includes(i.decision?.overall) && !i.screening).map((i) => i.candidate_id).filter(() => d));
  return (
    <div className="space-y-5">
      <div className="card p-5 grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <div>
          <label className="label" htmlFor="ap-req">Role</label>
          <select id="ap-req" className="input" value={requirementId || ''} onChange={(e) => setRequirementId(e.target.value)}>
            {reqs.map((r) => <option key={r.id} value={r.id}>{r.role_title}</option>)}
          </select>
          <div className="mt-3 flex gap-1 rounded-xl bg-slate-100 p-1 text-xs">
            {[['', 'All'], ['link', 'Applied with a link'], ['interest', 'Answered your card']].map(([v, l]) => (
              <button key={v} onClick={() => setSource(v)} className={`flex-1 rounded-lg px-2 py-1.5 font-semibold ${source === v ? 'bg-white text-brand-700 shadow-sm' : 'text-slate-600'}`}>{l}</button>
            ))}
          </div>
        </div>
        <div>
          <label className="label" htmlFor="ap-links">Verify applicants: paste their Linguify share links (one per line, up to 200)</label>
          <textarea id="ap-links" className="input min-h-[84px] font-mono text-xs" value={links} onChange={(e) => setLinks(e.target.value)} placeholder="https://…/p/AbCdEf…" />
          <div className="mt-2 flex items-center gap-3">
            <button disabled={busy || !links.trim()} onClick={add} className="btn-primary btn-sm">{busy ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}Verify</button>
            <span className="text-xs text-slate-500">Candidates put this link in their CV, LinkedIn or application. You see only what each link shares, while it is active.</span>
          </div>
        </div>
        {addMsg && (
          <ul className="lg:col-span-2 space-y-1 text-xs">
            {addMsg.map((r, i) => <li key={i} className={r.ok ? 'text-emerald-700' : 'text-red-600'}>{r.ok ? '✓' : '✗'} {r.input} {r.error || ''}</li>)}
          </ul>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Counts counts={data?.counts} value={filter} onChange={setFilter} />
        <div className="flex items-center gap-2">
          <button onClick={() => pick(true)} className="btn-ghost btn-sm">Select borderline and incomplete</button>
          <button disabled={!selected.length || busy || !status?.can_contact} onClick={screen} className="btn-primary btn-sm"><Send size={14} />Screening task to {selected.length}</button>
        </div>
      </div>
      {!status?.can_contact && <p className="flex gap-2 text-xs text-amber-700"><Info size={14} className="shrink-0" />{status?.blocked_reason === 'unverified' ? 'Requests and screening tasks need a verified organization.' : 'Contacting learners is paused for now.'}</p>}

      {data === null ? <div className="card h-32 animate-pulse bg-slate-100" /> : items.length === 0 ? <div className="card p-6 text-sm text-slate-500">No applicants here yet.</div> : (
        <ul className="space-y-3">
          {items.map((i) => (
            <li key={i.application_id} className={`card p-4 ${i.active ? '' : 'opacity-60'}`}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  {i.active && <input type="checkbox" className="mt-1 h-4 w-4" checked={selected.includes(i.candidate_id)} onChange={(e) => setSelected(e.target.checked ? [...selected, i.candidate_id] : selected.filter((x) => x !== i.candidate_id))} />}
                  <div>
                    <div className="font-semibold text-slate-900">{i.name}</div>
                    <div className="text-xs text-slate-500">
                      {i.source === 'interest' ? 'Answered your requirement card' : `Shared link${i.share?.purpose ? ` (${i.share.purpose === 'application' ? `application${i.share.audience ? ` to ${i.share.audience}` : ''}` : 'CV / LinkedIn'})` : ''}`}
                      {i.share?.expires_at ? ` · open until ${fmtDate(i.share.expires_at)}` : ''}
                      {i.screening ? ` · screening: ${i.screening}` : ''}
                      {!i.active && ' · the candidate ended this share'}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {i.decision && <DecisionBadge status={i.decision.overall} size="lg" />}
                  <select className="rounded-lg border-slate-200 py-1 text-xs" value={i.status} onChange={async (e) => { await updateApplication(i.application_id, { status: e.target.value }); load(); }}>
                    <option value="new">New</option><option value="shortlisted">Shortlisted</option><option value="not_selected">Not selected</option>
                  </select>
                </div>
              </div>
              {i.decision && (
                <>
                  <div className="mt-3"><DecisionRows decision={i.decision} compact /></div>
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {i.share?.path
                      ? <a href={i.share.path} target="_blank" rel="noopener noreferrer" className="btn-secondary btn-sm"><ExternalLink size={13} />Open shared profile</a>
                      : <button onClick={() => navigate(`/recruiter/candidate/${i.candidate_id}`)} className="btn-secondary btn-sm"><ExternalLink size={13} />Open profile</button>}
                    <button onClick={() => setOpen(open === i.application_id ? null : i.application_id)} className="btn-ghost btn-sm">{open === i.application_id ? <ChevronUp size={14} /> : <ChevronDown size={14} />}Why</button>
                    <Requests candidateId={i.candidate_id} requirementId={requirementId} invitations={i.invitations} contact={i.contact} canContact={status?.can_contact} onDone={load} />
                  </div>
                  {open === i.application_id && <div className="mt-3"><DecisionRows decision={i.decision} /></div>}
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {data?.method && <p className="text-[11px] text-slate-400">{data.method}</p>}
    </div>
  );
}

// --- the opted-in pool ------------------------------------------------------------------------------------------

const FIT_LABEL = { ready: 'Fits now', above: 'Above this', close: 'Almost', goal: 'Later goal' };

/** The roles a candidate's English fits: the same list, in the same order, that the learner sees. */
export function SuggestedRoles({ roles = [], goal, own }) {
  if (!roles.length && !goal) return null;
  return (
    <div className="mt-3 border-t border-slate-100 pt-3">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Suggested roles{own ? ` · follows ${own}` : ''}</div>
      <ul className="mt-1.5 space-y-1">
        {roles.map((r) => (
          <li key={`${r.role_id}-${r.tier}`} className="flex items-center justify-between gap-2 text-sm">
            <span className="min-w-0 truncate text-slate-800">{r.title} <span className="text-xs text-slate-500">· {r.category_name}</span></span>
            <span className="flex shrink-0 items-center gap-1.5"><span className="badge-gray">{r.level}</span>
              <span className={r.status === 'ready' || r.status === 'above' ? 'badge-green' : 'badge-amber'}>{FIT_LABEL[r.status] || r.status}</span></span>
          </li>
        ))}
      </ul>
      {goal && <p className="mt-1.5 text-xs text-slate-600">Candidate's goal: <span className="font-medium text-slate-800">{goal.title}</span> ({goal.level}{goal.status ? `, ${(FIT_LABEL[goal.status] || goal.status).toLowerCase()}` : ''})</p>}
    </div>
  );
}

function PoolTab({ status }) {
  const navigate = useNavigate();
  const [reqs, setReqs] = useState([]);
  const [rid, setRid] = useState('');
  const [filter, setFilter] = useState('meets');
  const [category, setCategory] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { fetchRequirements().then((r) => { setReqs(r.data.requirements || []); setRid(r.data.requirements?.[0]?.id || ''); }).catch(() => {}); }, []);
  const load = () => {
    if (!status?.verified) return;
    fetchPool({ requirement_id: rid || undefined, decision: filter || undefined, category: category || undefined, page })
      .then((r) => { setData(r.data); setError(''); }).catch((e) => setError(errText(e, 'Could not load the pool.')));
  };
  useEffect(() => { setData(null); load(); }, [rid, filter, category, page, status]);
  useLiveRefresh(load, [rid, filter, category, page, status]);
  const req = reqs.find((r) => r.id === rid);
  if (!status?.verified) return <div className="card p-6 text-sm text-slate-500">The pool of learners open to recruiters is available once your organization is verified.</div>;
  return (
    <div className="space-y-4">
      <div className="card p-5 flex flex-wrap items-end gap-4">
        <div className="min-w-[16rem] flex-1">
          <label className="label" htmlFor="pl-req">Against requirement</label>
          <select id="pl-req" className="input" value={rid} onChange={(e) => { setRid(e.target.value); setCategory(''); setPage(1); }}>
            <option value="">General level B2 (no requirement)</option>
            {reqs.map((r) => <option key={r.id} value={r.id}>{r.role_title}</option>)}
          </select>
        </div>
        <div className="min-w-[14rem]">
          <label className="label" htmlFor="pl-cat">Job category</label>
          <select id="pl-cat" className="input" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
            <option value="">{req?.catalogue_category ? "The requirement's category" : 'All categories'}</option>
            {(data?.categories || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>
        <p className="max-w-xl text-xs text-slate-500">{data?.notice || 'Learners who chose to be visible to recruiters, grouped by the requirement. Not ranked by score: verified and recent evidence comes first, then a daily rotation.'}</p>
      </div>
      <Counts counts={data?.counts} value={filter} onChange={(v) => { setFilter(v); setPage(1); }} />
      {error && <p className="text-sm text-red-600">{error}</p>}
      {data === null ? <div className="card h-32 animate-pulse bg-slate-100" /> : (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {data.items.map((c) => (
              <div key={c.candidate_id} className="card p-4">
                <div className="flex items-start justify-between gap-2">
                  <div><div className="font-semibold text-slate-900">{c.name}</div><div className="text-xs text-slate-500">{c.role} · {c.decision?.evidence?.sessions || 0} sessions{c.decision?.evidence?.screening_sessions ? ' · verified screening' : ''}</div></div>
                  <DecisionBadge status={c.decision?.overall} />
                </div>
                <div className="mt-2"><DecisionRows decision={c.decision} compact /></div>
                <SuggestedRoles roles={c.roles} goal={c.goal} own={c.own_category} />
                <button onClick={() => navigate(`/recruiter/candidate/${c.candidate_id}${category ? `?category=${category}` : ''}`)} className="btn-secondary btn-sm mt-3"><ExternalLink size={13} />Open profile</button>
              </div>
            ))}
          </div>
          {data.total > data.per_page && (
            <div className="flex items-center justify-center gap-3 text-sm">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="btn-secondary btn-sm">Previous</button>
              <span>{page} / {Math.ceil(data.total / data.per_page)}</span>
              <button disabled={page * data.per_page >= data.total} onClick={() => setPage(page + 1)} className="btn-secondary btn-sm">Next</button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function SentRequests() {
  const [rows, setRows] = useState(null);
  const load = () => fetchSentInvitations().then((r) => setRows(r.data.invitations || [])).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  if (!rows?.length) return null;
  return (
    <div>
      <h2 className="section-title mb-3">Requests to candidates</h2>
      <div className="card divide-y divide-slate-100">
        {rows.map((r) => (
          <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
            <span>{r.candidate_name} · {r.kind === 'contact' ? 'contact details' : 'full reports'}{r.role_title ? ` · ${r.role_title}` : ''}</span>
            <span className="flex items-center gap-2">
              {r.contact && <span className="badge-green"><Mail size={12} />{r.contact.email}</span>}
              <span className={r.status === 'accepted' ? 'badge-green' : r.status === 'pending' ? 'badge-brand' : 'badge-gray'}>{r.status}</span>
              {r.status === 'pending' && <button onClick={async () => { await withdrawInvitation(r.id); load(); }} className="btn-ghost btn-sm">Withdraw</button>}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

/** The recruiter's side of Linguify: verify the English of the candidates you already have (from CVs, LinkedIn,
 *  your own applications) against a requirement you set, rather than searching a database. */
const RECRUITER_TABS = ['requirements', 'applicants', 'pool', 'screenings', 'organisation'];

export default function RecruiterHub() {
  // the tab is part of the address (?tab=), so the menu, links in notifications and the back button all work
  const [params, setParams] = useSearchParams();
  const tab = RECRUITER_TABS.includes(params.get('tab')) ? params.get('tab') : 'requirements';
  const setTab = (id) => setParams(id === 'requirements' ? {} : { tab: id });
  const [status, setStatus] = useState(null);
  const [requirementId, setRequirementId] = useState('');
  const loadStatus = () => fetchRecruiterStatus().then((r) => setStatus(r.data)).catch(() => setStatus(null));
  useEffect(() => { loadStatus(); }, []);
  const tabs = [['requirements', 'Role requirements', ListChecks], ['applicants', 'Applicants', Users],
                ['pool', 'Open to recruiters', Globe2], ['screenings', 'Screening tasks', Send], ['organisation', 'Organization', Building2]];
  return (
    <div className="mt-8 space-y-6">
      {status && !status.verified && (status.organisation?.submitted ? (
        <div className="flex gap-3 rounded-xl border border-slate-200 border-l-4 border-l-amber-500 bg-white p-4 text-sm text-slate-700 shadow-card">
          <ShieldAlert size={20} className="shrink-0 text-amber-600" />
          <div><strong className="text-slate-900">Your organization details are with an administrator.</strong> You will get a notification as soon as they are approved; then every recruiter feature opens, including contacting learners. Until then you can set requirements and check applicants who send you their link. <button onClick={() => setTab('organisation')} className="font-semibold text-brand-700 underline">View details</button></div>
        </div>
      ) : (
        <div className="flex gap-3 rounded-xl border border-slate-200 border-l-4 border-l-amber-500 bg-white p-4 text-sm text-slate-700 shadow-card">
          <ShieldAlert size={20} className="shrink-0 text-amber-600" />
          <div><strong className="text-slate-900">Verify your organization to use every feature.</strong> Add your organization's details; an administrator checks them and approves your account, usually within one working day. Until then you can set requirements and check applicants who send you their link. <button onClick={() => setTab('organisation')} className="font-semibold text-brand-700 underline">Add organization details</button></div>
        </div>
      ))}
      {status?.blocked_reason === 'under_review' && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Learners have reported your requests. Contacting learners is paused until an administrator has reviewed them.</div>
      )}
      {status?.verified && <p className="flex items-center gap-2 text-sm text-emerald-700"><ShieldCheck size={16} />Verified organization: {status.organisation?.name}</p>}
      <div className="tabbar" role="tablist">
        {tabs.map(([id, label, Icon]) => (
          <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={`tab ${tab === id ? 'tab-active' : ''}`}><Icon size={15} />{label}</button>
        ))}
      </div>
      {tab === 'requirements' && <RequirementsTab status={status} onOpen={(id) => { setRequirementId(id); setTab('applicants'); }} />}
      {tab === 'applicants' && <ApplicantsTab requirementId={requirementId} setRequirementId={setRequirementId} status={status} />}
      {tab === 'pool' && <PoolTab status={status} />}
      {tab === 'screenings' && <div className="space-y-6"><SentRequests /><RecruiterScreenings /></div>}
      {tab === 'organisation' && <OrganisationPanel status={status} onSaved={loadStatus} />}
    </div>
  );
}
