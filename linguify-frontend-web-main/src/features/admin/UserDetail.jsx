import React, { useCallback, useEffect, useState } from 'react';
import {
  UserCheck, Ban, CheckCircle2, KeyRound, Trash2, Save, Gift, XCircle, GraduationCap, School,
  History, CreditCard, Mic, UserCog, ShieldCheck, Lock,
} from 'lucide-react';
import {
  fetchUserDetail, updateUser, resetPassword, eraseUser, grantPlan, cancelSubscription, fetchAudit,
  setOrgVerified, resolveRecruiterReport, approveAndVerify,
} from '../../api/admin';
import {
  Drawer, Panel, Facts, Table, Notice, Loading, Empty, useFormat, ROLES, STATUS_BADGE, PAYMENT_BADGE,
  errorText,
} from './ui';
import { PasswordReveal } from './CreateUserModal';
import { describeAction } from './ActivityTab';

const LEARNER_ROLES = ['School Student', 'University Student', 'Working Professional'];
const pick = (u) => ({
  full_name: u.full_name || '', country: u.country || '', role: u.role,
  ...(LEARNER_ROLES.includes(u.role) ? { pathway: u.pathway || 'CEFR' } : {}),
  ...(u.role === 'Teacher' ? { teaching_pathways: u.teaching_pathways || 'BOTH' } : {}),
});

function AccountEditor({ user, disabled, onSaved }) {
  const { t, role } = useFormat();
  const [form, setForm] = useState(pick(user));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => { setForm(pick(user)); }, [user]);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const dirty = JSON.stringify(form) !== JSON.stringify(pick(user));

  const save = async () => {
    if (form.role !== user.role && !window.confirm(t('admin.confirmRole', { email: user.email, role: role(form.role) }))) return;
    setBusy(true);
    setError('');
    try { await updateUser(user.id, form); onSaved(t('admin.saved')); } catch (e) { setError(errorText(e, t('admin.actionFailed'))); }
    setBusy(false);
  };

  return (
    <div>
      {error && <Notice tone="red">{error}</Notice>}
      <div className="grid gap-3 sm:grid-cols-2">
        <div><label className="label" htmlFor="ud-name">{t('common.fullName')}</label><input id="ud-name" className="input" disabled={disabled} value={form.full_name} onChange={set('full_name')} /></div>
        <div><label className="label" htmlFor="ud-country">{t('common.country')}</label><input id="ud-country" className="input" disabled={disabled} value={form.country} onChange={set('country')} /></div>
        <div><label className="label" htmlFor="ud-role">{t('admin.colRole')}</label>
          <select id="ud-role" className="input" disabled={disabled} value={form.role} onChange={set('role')}>{ROLES.map((r) => <option key={r} value={r}>{role(r)}</option>)}</select></div>
        {'pathway' in form && (
          <div><label className="label" htmlFor="ud-path">{t('admin.colPathway')}</label>
            <select id="ud-path" className="input" disabled={disabled} value={form.pathway} onChange={set('pathway')}><option value="CEFR">CEFR</option><option value="IELTS">IELTS</option></select></div>
        )}
        {'teaching_pathways' in form && (
          <div><label className="label" htmlFor="ud-tp">{t('site.tpLabel')}</label>
            <select id="ud-tp" className="input" disabled={disabled} value={form.teaching_pathways} onChange={set('teaching_pathways')}>
              <option value="CEFR">CEFR</option><option value="IELTS">IELTS</option><option value="BOTH">CEFR + IELTS</option>
            </select></div>
        )}
      </div>
      {!disabled && (
        <div className="mt-3 flex items-center justify-between gap-3">
          <p className="text-xs text-slate-500">{t('admin.roleChangeNote')}</p>
          <button onClick={save} disabled={!dirty || busy} className="btn-primary btn-sm"><Save size={14} />{t('common.save')}</button>
        </div>
      )}
    </div>
  );
}

/** Activity only: how many assessments and when. Scores, answers and reports stay between the learner and the
 *  teacher they choose to send a report to (data minimisation, hosting/ADMIN_PRIVACY.md). */
function LearningSection({ learning }) {
  const { t, date } = useFormat();
  if (learning == null) return <Notice tone="amber">{t('admin.serviceDown')}</Notice>;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          [t('admin.assessmentsDone'), learning.total_sessions || 0],
          [t('site.answersRecorded'), learning.answers || 0],
          [t('site.firstAssessment'), date(learning.first_assessment)],
          [t('site.lastAssessment'), date(learning.last_assessment)],
        ].map(([label, value]) => (
          <div key={label} className="rounded-lg border border-slate-200 p-3"><div className="text-xs text-slate-500">{label}</div><div className="mt-1 text-lg font-semibold text-slate-900">{value}</div></div>
        ))}
      </div>
      {learning.pending_review > 0 && <p className="text-sm text-slate-600">{t('site.withTeacher', { n: learning.pending_review })}</p>}
      <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm text-slate-600">
        <Lock size={15} className="mt-0.5 shrink-0 text-slate-400" />{t('site.adminLearnerPrivate')}
      </div>
    </div>
  );
}

function PlanSection({ detail, onChanged, setNotice }) {
  const { t, date, money, status } = useFormat();
  const [plan, setPlan] = useState(detail.plans[0]?.code || '');
  const [days, setDays] = useState('');
  const [busy, setBusy] = useState(false);
  const ent = detail.entitlement;

  const grant = async () => {
    setBusy(true);
    try {
      await grantPlan(detail.user.id, { plan_code: plan, days: days ? Number(days) : undefined });
      setNotice({ tone: 'green', text: t('admin.planGranted') });
      setDays('');
      onChanged();
    } catch (e) { setNotice({ tone: 'red', text: errorText(e, t('admin.actionFailed')) }); }
    setBusy(false);
  };
  const cancel = async (sub) => {
    if (!window.confirm(t('admin.confirmCancelPlan', { plan: sub.plan_name }))) return;
    try { await cancelSubscription(sub.id); setNotice({ tone: 'green', text: t('admin.planCancelled') }); onChanged(); } catch (e) { setNotice({ tone: 'red', text: errorText(e, t('admin.actionFailed')) }); }
  };

  return (
    <div className="space-y-5">
      {ent && (
        <div className="rounded-xl border border-slate-200 p-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><span className="text-slate-500">{t('admin.currentPlan')}: </span><strong>{ent.plan_name}</strong>
              {ent.source === 'institution' && <span className="ml-2 badge-brand">{t('admin.viaInstitution')}</span>}</div>
            {ent.renews_or_ends && <span className="text-xs text-slate-500">{t('admin.until', { date: date(ent.renews_or_ends) })}</span>}
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {Object.entries(ent.limits || {}).map(([k, v]) => (
              <span key={k} className="badge-gray">{t(`admin.usage.${k}`)}: {ent.used?.[k] ?? 0} / {v ?? '∞'}</span>
            ))}
          </div>
        </div>
      )}
      {detail.plans.length > 0 && (
        <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-800"><Gift size={16} className="text-brand-600" />{t('admin.grantPlan')}</div>
          <p className="mb-3 text-xs text-slate-500">{t('admin.grantPlanNote')}</p>
          <div className="flex flex-wrap gap-2">
            <select className="input w-auto flex-1" value={plan} onChange={(e) => setPlan(e.target.value)} aria-label={t('admin.colPlan')}>
              {detail.plans.map((p) => <option key={p.code} value={p.code}>{p.name} ({t('admin.daysN', { n: p.days })})</option>)}
            </select>
            <input type="number" min="1" max="730" className="input w-32" placeholder={t('admin.days')} value={days} onChange={(e) => setDays(e.target.value)} aria-label={t('admin.days')} />
            <button onClick={grant} disabled={busy || !plan} className="btn-primary">{t('admin.grant')}</button>
          </div>
        </div>
      )}
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">{t('admin.subscriptions')}</h3>
        <Table rows={detail.subscriptions} empty={t('admin.noSubscriptions')} columns={[
          { key: 'plan_name', label: t('admin.colPlan'), render: (s) => <>{s.plan_name}{s.seats > 1 ? ` × ${s.seats}` : ''}{s.granted_by_admin && <span className="ml-2 badge-brand">{t('admin.granted')}</span>}</> },
          { key: 'status', label: t('admin.colStatus'), render: (s) => <span className={s.status === 'active' ? 'badge-green' : 'badge-gray'}>{status(s.status)}</span> },
          { key: 'period', label: t('admin.colPeriod'), className: 'whitespace-nowrap', render: (s) => `${date(s.period_start)} – ${date(s.period_end)}` },
          { key: 'a', label: '', className: 'text-right', render: (s) => s.status === 'active' && <button onClick={() => cancel(s)} className="btn-sm btn bg-red-50 text-red-700 hover:bg-red-100"><XCircle size={14} />{t('common.cancel')}</button> },
        ]} />
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">{t('admin.tabPayments')}</h3>
        <Table rows={detail.payments} rowKey="order_id" empty={t('admin.noPayments')} columns={[
          { key: 'order_id', label: t('admin.colOrder'), render: (p) => <span className="font-mono text-xs">{p.order_id}</span> },
          { key: 'plan_name', label: t('admin.colPlan') },
          { key: 'amount', label: t('admin.colAmount'), className: 'text-right whitespace-nowrap', render: (p) => money(p.amount, p.currency) },
          { key: 'status', label: t('admin.colStatus'), render: (p) => <span className={PAYMENT_BADGE[p.status] || 'badge-red'}>{status(p.status)}</span> },
          { key: 'created_at', label: t('admin.colDate'), className: 'whitespace-nowrap', render: (p) => date(p.created_at) },
        ]} />
      </div>
    </div>
  );
}

function SessionsSection({ sessions }) {
  const { t, dateTime, status } = useFormat();
  if (sessions == null) return <Notice tone="amber">{t('admin.serviceDown')}</Notice>;
  return (
    <Table rows={sessions} rowKey="session_id" empty={t('admin.noSessions')} columns={[
      { key: 'created_at', label: t('site.colStarted'), render: (s) => <span className="whitespace-nowrap">{dateTime(s.created_at)}</span> },
      { key: 'track', label: t('site.colTrack'), render: (s) => t(s.track === 'workplace' ? 'rep.trackWorkplace' : 'rep.trackGeneral') },
      { key: 'parts', label: t('site.colParts'), render: (s) => s.parts },
      { key: 'status', label: t('admin.colStatus'), render: (s) => <span className={s.status === 'COMPLETED' ? 'badge-green' : 'badge-gray'}>{status(s.status)}</span> },
    ]} />
  );
}

function ActivitySection({ userId }) {
  const fmt = useFormat();
  const [rows, setRows] = useState(null);
  useEffect(() => { fetchAudit({ target_id: userId, per_page: 50 }).then((r) => setRows(r.data.entries)).catch(() => setRows([])); }, [userId]);
  if (!rows) return <Loading />;
  if (!rows.length) return <Empty>{fmt.t('admin.noActivity')}</Empty>;
  return (
    <ul className="space-y-2 text-sm">
      {rows.map((r) => (
        <li key={r.id} className="flex flex-wrap justify-between gap-2 border-b border-slate-100 pb-2">
          <span>{describeAction(r, fmt)}</span>
          <span className="text-xs text-slate-400">{r.actor_email || fmt.t('admin.system')} · {fmt.dateTime(r.created_at)}</span>
        </li>
      ))}
    </ul>
  );
}

// A teacher's institution: what they declared, the automatic signals, the checks the administrator made, and the
// verification itself (learners see the verified badge). Verifying needs at least one recorded check.
const TEACHER_CHECK_LABELS = [
  ['staff_page', "Found the teacher on the institution's public staff page"],
  ['institution_contacted', 'Contacted the institution (phone or official e-mail) and it confirmed the teacher'],
  ['staff_id_seen', 'Saw a staff ID, appointment letter or teacher registration'],
  ['work_email', "The teacher's e-mail is on the institution's own domain"],
];

function TeacherVerifySection({ detail, onChanged, setNotice }) {
  const { dateTime } = useFormat();
  const org = detail.user.organisation || {};
  const saved = org.checks || {};
  const [checks, setChecks] = useState(() => Object.fromEntries(TEACHER_CHECK_LABELS.map(([k]) => [k, Boolean(saved[k])])));
  const [note, setNote] = useState(saved.note || '');
  const [busy, setBusy] = useState(false);
  const link = (url) => (url ? <a href={/^https?:/.test(url) ? url : `https://${url}`} target="_blank" rel="noopener noreferrer nofollow" className="break-all underline">{url}</a> : '—');
  if (!org.name) return <Empty>The teacher has not given their institution yet.</Empty>;
  const run = async (body, text) => {
    setBusy(true);
    try { await updateUser(detail.user.id, body); onChanged(text); }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, 'Could not save.') }); }
    setBusy(false);
  };
  const anyCheck = Object.values(checks).some(Boolean);
  return (
    <div className="space-y-5">
      <Facts items={[
        ['Institution', org.name],
        ['Type', org.type || '—'],
        ['Position', org.position || '—'],
        ['Website', link(org.website)],
        ['Staff page', link(org.staff_page)],
        ['Staff ID / registration', org.registration || '—'],
        ['Declared', org.declared_at ? dateTime(org.declared_at) : 'No'],
        ['Verified', org.verified ? dateTime(org.verified_at) : 'No'],
      ]} />
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Automatic signals (not proof on their own)</h3>
        <div className="flex flex-wrap gap-2 text-xs">
          <span className={org.work_email ? 'badge-green' : 'badge-gray'}>{org.work_email ? 'Work e-mail' : 'Personal mailbox (allowed)'}</span>
          <span className={org.domain_match ? 'badge-green' : 'badge-gray'}>{org.domain_match ? 'E-mail matches the website' : 'E-mail does not match the website'}</span>
          <span className={org.known ? 'badge-green' : 'badge-amber'}>{org.known ? `Listed institution: ${org.known.name} (by ${org.known.by})` : 'Not in the institution list'}</span>
        </div>
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Checks you made</h3>
        <ul className="space-y-2">
          {TEACHER_CHECK_LABELS.map(([k, label]) => (
            <li key={k}><label className="flex items-start gap-2.5 text-sm text-slate-700">
              <input type="checkbox" className="mt-0.5 h-4 w-4 accent-brand-600" checked={checks[k]} onChange={(e) => setChecks({ ...checks, [k]: e.target.checked })} />{label}
            </label></li>
          ))}
        </ul>
        <input className="input mt-3 text-sm" maxLength={300} placeholder="Note for the record (who you spoke to, what you saw)" value={note} onChange={(e) => setNote(e.target.value)} />
        {saved.at && <p className="mt-1 text-xs text-slate-400">Last recorded by {saved.by} · {dateTime(saved.at)}</p>}
      </div>
      <div className="flex flex-wrap gap-2">
        <button disabled={busy} onClick={() => run({ teacher_checks: { ...checks, note } }, 'Checks recorded.')} className="btn-secondary btn-sm">Save checks</button>
        {org.verified
          ? <button disabled={busy} onClick={() => run({ org_verified: false }, 'Verification removed.')} className="btn-secondary btn-sm">Remove verification</button>
          : <button disabled={busy || !anyCheck} onClick={() => run({ teacher_checks: { ...checks, note }, org_verified: true }, 'Teacher verified.')} className="btn-success btn-sm"><ShieldCheck size={14} />Verify teacher</button>}
      </div>
      <p className="text-xs text-slate-500">Approving the account lets the teacher sign in; verifying adds the badge learners see. A teacher only ever sees learners who joined their class with its code. Changing the institution later removes the verification.</p>
    </div>
  );
}

// A recruiter's organization, its verification, contact limits and learners' reports
function TrustSection({ detail, onChanged, setNotice }) {
  const { dateTime } = useFormat();
  const tr = detail.trust;
  const org = detail.user.organisation || {};
  if (!tr) return <Empty>Not a recruiter account.</Empty>;
  const verify = async (v) => {
    try {
      if (v && detail.user.status === 'pending') await approveAndVerify(detail.user.id); else await setOrgVerified(detail.user.id, v);
      onChanged(v ? 'Organization verified. The recruiter has been notified.' : 'Verification removed.');
    }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, 'Could not change the verification.') }); }
  };
  const resolve = async (id, status) => {
    try { await resolveRecruiterReport(id, status); onChanged(status === 'upheld' ? 'Report upheld. Suspend the account or remove the verification if needed.' : 'Report dismissed.'); }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, 'Could not update the report.') }); }
  };
  return (
    <div className="space-y-5">
      <Facts items={[
        ['Organization', org.name || '—'],
        ['Website', org.website ? <a href={/^https?:/.test(org.website) ? org.website : `https://${org.website}`} target="_blank" rel="noopener noreferrer nofollow" className="underline">{org.website}</a> : '—'],
        ['Business registration', org.registration || '—'],
        ['E-mail on the organization domain', org.domain_match ? 'Yes' : 'No'],
        ['Work e-mail (not a free mailbox)', org.work_email ? 'Yes' : 'No'],
        ['Verified', org.verified ? dateTime(org.verified_at) : 'No'],
        ['Contact status', tr.can_contact ? 'Can contact learners' : (tr.blocked_reason || '').replace('_', ' ')],
        ['Last 30 days', `${tr.invitations_30d} requests · ${tr.screenings_30d} screening tasks · ${tr.requirements} requirements`],
      ]} />
      <div className="flex flex-wrap gap-2">
        {org.verified
          ? <button onClick={() => verify(false)} className="btn-secondary btn-sm">Remove verification</button>
          : <button onClick={() => verify(true)} disabled={!org.name} className="btn-success btn-sm"><ShieldCheck size={14} />{detail.user.status === 'pending' ? 'Approve and verify organization' : 'Verify organization'}</button>}
      </div>
      <p className="text-xs text-slate-500">Pilot procedure: check that the organization exists (website or registration number), that the recruiter works there (for example a call or an e-mail to the organization) and, where possible, that the e-mail is on the organization's domain. Verifying also activates a pending account and gives the recruiter every recruiter feature.</p>
      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-700">Reports from learners ({tr.open_reports} open)</h3>
        <Table rows={tr.reports} empty="No reports." columns={[
          { key: 'reason', label: 'Reason' },
          { key: 'detail', label: 'Detail', render: (r) => r.detail || '—' },
          { key: 'created_at', label: 'Date', render: (r) => dateTime(r.created_at) },
          { key: 'status', label: 'Status', render: (r) => r.status === 'open' ? (
            <span className="flex gap-1"><button onClick={() => resolve(r.id, 'upheld')} className="btn-sm btn bg-red-50 text-red-700">Uphold</button>
              <button onClick={() => resolve(r.id, 'dismissed')} className="btn-secondary btn-sm">Dismiss</button></span>) : r.status },
        ]} />
      </div>
    </div>
  );
}

export default function UserDetail({ userId, me, onClose, onChanged }) {
  const { t, date, dateTime, role, status } = useFormat();
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState(null);
  const [password, setPassword] = useState(null);
  const [section, setSection] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    fetchUserDetail(userId).then((r) => { setDetail(r.data); setError(''); })
      .catch((e) => setError(e?.response?.status === 404 ? t('admin.userGone') : t('admin.loadFailed')));
  }, [userId, t]);
  useEffect(() => { setDetail(null); setPassword(null); setNotice(null); load(); }, [load]);

  const changed = (text) => { if (text) setNotice({ tone: 'green', text }); load(); onChanged?.(); };

  const setStatusTo = async (next) => {
    setBusy(true);
    try { await updateUser(userId, { status: next }); changed(t(next === 'suspended' ? 'admin.suspended' : (detail.user.status === 'pending' ? 'admin.approved' : 'admin.reactivated'), { email: detail.user.email })); }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, t('admin.actionFailed')) }); }
    setBusy(false);
  };
  const reset = async () => {
    if (!window.confirm(t('admin.confirmReset', { email: detail.user.email }))) return;
    try { const r = await resetPassword(userId); setPassword(r.data.temporary_password); changed(); }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, t('admin.actionFailed')) }); }
  };
  const erase = async () => {
    if (!window.confirm(t('admin.confirmErase', { email: detail.user.email }))) return;
    setBusy(true);
    try { await eraseUser(userId); onChanged?.(); onClose(t('admin.erased', { email: detail.user.email })); }
    catch (e) { setNotice({ tone: 'red', text: errorText(e, t('admin.actionFailed')) }); setBusy(false); }
  };

  const u = detail?.user;
  const self = u && u.id === me;
  const sections = [
    ...(LEARNER_ROLES.includes(u?.role) ? [{ id: 'learning', label: t('admin.secLearning'), icon: GraduationCap }] : []),
    ...(u?.role === 'Recruiter' ? [{ id: 'trust', label: 'Organization', icon: ShieldCheck }] : []),
    ...(u?.role === 'Teacher' ? [{ id: 'institution', label: 'Institution', icon: ShieldCheck }] : []),
    { id: 'plan', label: t('admin.secPlan'), icon: CreditCard },
    { id: 'classes', label: t('admin.secClasses'), icon: School },
    { id: 'sessions', label: t('admin.secSessions'), icon: Mic },
    { id: 'activity', label: t('admin.secActivity'), icon: History },
  ];
  const current = sections.some((x) => x.id === section) ? section : sections[0]?.id;

  return (
    <Drawer onClose={() => onClose()} title={u ? (u.full_name || u.email) : t('common.loading')}
      subtitle={u && <span className="flex flex-wrap items-center gap-2">{u.full_name && u.email}<span className="badge-gray">{role(u.role)}</span><span className={STATUS_BADGE[u.status] || 'badge-gray'}>{status(u.status)}</span></span>}>
      {error ? <Notice tone="red">{error}</Notice> : !detail ? <Loading /> : (
        <div className="space-y-6">
          {notice && <Notice tone={notice.tone} onClose={() => setNotice(null)}>{notice.text}</Notice>}
          {password && <PasswordReveal email={u.email} password={password} />}

          {!self && (
            <div className="flex flex-wrap gap-2">
              {u.status === 'pending' && <button disabled={busy} onClick={() => setStatusTo('active')} className="btn-success btn-sm"><UserCheck size={14} />{t('admin.approve')}</button>}
              {u.status === 'suspended' && <button disabled={busy} onClick={() => setStatusTo('active')} className="btn-secondary btn-sm"><CheckCircle2 size={14} />{t('admin.reactivate')}</button>}
              {u.status === 'active' && u.role !== 'Admin' && <button disabled={busy} onClick={() => setStatusTo('suspended')} className="btn-secondary btn-sm"><Ban size={14} />{t('admin.suspend')}</button>}
              <button disabled={busy} onClick={reset} className="btn-secondary btn-sm"><KeyRound size={14} />{t('admin.resetPassword')}</button>
              {u.role !== 'Admin' && <button disabled={busy} onClick={erase} className="btn-sm btn bg-red-50 text-red-700 hover:bg-red-100" title={t('admin.eraseHint')}><Trash2 size={14} />{t('admin.erase')}</button>}
            </div>
          )}
          {self && <Notice tone="amber">{t('admin.thisIsYou')}</Notice>}

          <Panel title={<span className="flex items-center gap-2"><UserCog size={18} className="text-slate-500" />{t('admin.account')}</span>}>
            <Facts items={[
              [t('admin.colJoined'), dateTime(u.created_at)],
              [t('admin.colLastLogin'), dateTime(u.last_login_at)],
              [t('admin.uiLanguage'), u.ui_language || t('admin.notSet')],
              [t('admin.emailVerified'), u.is_verified ? t('admin.yes') : t('admin.no')],
              [t('admin.recruiterVisible'), u.recruiter_visible ? t('admin.yes') : t('admin.no')],
              [t('admin.userId'), <span className="font-mono text-xs">{u.id}</span>],
            ]} />
            <div className="mt-5 border-t border-slate-100 pt-4"><AccountEditor user={u} disabled={self} onSaved={changed} /></div>
          </Panel>

          <div className="tabbar">
            {sections.map(({ id, label, icon: Icon }) => (
              <button key={id} onClick={() => setSection(id)}
                className={`tab ${current === id ? 'tab-active' : ''}`}>
                <Icon size={15} className="shrink-0" />{label}
              </button>
            ))}
          </div>

          <Panel>
            {current === 'learning' && <LearningSection learning={detail.learning} />}
            {current === 'plan' && (u.role === 'Admin' ? <Empty>{t('admin.noPlanForAdmin')}</Empty> : <PlanSection detail={detail} onChanged={changed} setNotice={setNotice} />)}
            {current === 'classes' && (
              <div className="space-y-5">
                <div>
                  <h3 className="mb-2 text-sm font-semibold text-slate-700">{t('admin.enrolledIn')}</h3>
                  <Table rows={detail.enrollments} rowKey="class_code" empty={t('admin.noEnrollments')} columns={[
                    { key: 'class_code', label: t('admin.colCode'), render: (e) => <span className="font-mono">{e.class_code}</span> },
                    { key: 'class_name', label: t('admin.colClass'), render: (e) => e.class_name || '—' },
                    { key: 'teacher', label: t('admin.colTeacher'), render: (e) => e.teacher || '—' },
                    { key: 'joined_at', label: t('admin.colJoined'), render: (e) => date(e.joined_at) },
                  ]} />
                </div>
                {u.role === 'Teacher' && (
                  <div>
                    <h3 className="mb-2 text-sm font-semibold text-slate-700">{t('admin.classesTaught')}</h3>
                    <Table rows={detail.classes_taught} empty={t('admin.noClasses')} columns={[
                      { key: 'class_code', label: t('admin.colCode'), render: (c) => <span className="font-mono">{c.class_code}</span> },
                      { key: 'class_name', label: t('admin.colClass') },
                      { key: 'students', label: t('admin.colStudents') },
                      { key: 'created_at', label: t('admin.colCreated'), render: (c) => date(c.created_at) },
                    ]} />
                  </div>
                )}
                <p className="text-sm text-slate-500">{t('admin.messagesSummary', { sent: detail.messages.sent, received: detail.messages.received })}</p>
              </div>
            )}
            {current === 'sessions' && <SessionsSection sessions={detail.sessions} />}
            {current === 'activity' && <ActivitySection userId={u.id} key={JSON.stringify(notice)} />}
            {current === 'institution' && <TeacherVerifySection key={JSON.stringify(u.organisation?.checks || {})} detail={detail} onChanged={changed} setNotice={setNotice} />}
            {current === 'trust' && <TrustSection detail={detail} onChanged={changed} setNotice={setNotice} />}
          </Panel>
        </div>
      )}
    </Drawer>
  );
}
