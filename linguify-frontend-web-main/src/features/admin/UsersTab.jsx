import React, { useCallback, useEffect, useState } from 'react';
import { Search, Clock, UserPlus, Download, UserCheck, CheckCircle2, Ban, ChevronRight, Building2, BadgeCheck } from 'lucide-react';
import { fetchUsers, setUserStatus, exportUsers, approveAndVerify } from '../../api/admin';
import { Panel, Table, Pager, Notice, useFormat, ROLES, STATUS_BADGE, errorText } from './ui';
import CreateUserModal from './CreateUserModal';

const PER_PAGE = 20;
const LEARNER_ROLES = ['School Student', 'University Student', 'Working Professional'];
const TP_LABEL = { CEFR: 'CEFR', IELTS: 'IELTS', BOTH: 'CEFR + IELTS' };

/** The assessment pathway a learner follows, or the pathways a teacher chose to teach; recruiters and admins have none. */
export function pathwayOf(u) {
  if (LEARNER_ROLES.includes(u.role)) return u.pathway || '—';
  if (u.role === 'Teacher') return TP_LABEL[u.teaching_pathways] || TP_LABEL.BOTH;
  return '—';
}
const waitingVerification = (u) => ['Recruiter', 'Teacher'].includes(u.role) && u.organisation?.submitted && !u.organisation?.verified;

export default function UsersTab({ me, initialFilters, onOpenUser, onChanged }) {
  const { t, date, role, status } = useFormat();
  const [filters, setFilters] = useState({ q: '', role: '', status: '', verification: '', ...initialFilters });
  const [query, setQuery] = useState(filters.q);
  const [data, setData] = useState({ users: [], total: 0 });
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(null);
  const [notice, setNotice] = useState(null);
  const [creating, setCreating] = useState(false);
  const [exporting, setExporting] = useState(false);

  useEffect(() => { setFilters((f) => ({ ...f, ...initialFilters })); setPage(1); }, [initialFilters]);
  // search as you type, without a request per key press
  useEffect(() => {
    const id = setTimeout(() => { setFilters((f) => (f.q === query ? f : { ...f, q: query })); setPage(1); }, 300);
    return () => clearTimeout(id);
  }, [query]);

  const load = useCallback(() => {
    fetchUsers({ ...filters, page, per_page: PER_PAGE })
      .then((r) => setData(r.data))
      .catch(() => setNotice({ tone: 'red', text: t('admin.loadFailed') }));
  }, [filters, page, t]);
  useEffect(() => { load(); }, [load]);

  const setFilter = (key, value) => { setFilters((f) => ({ ...f, [key]: value })); setPage(1); };

  const act = async (e, user, next) => {
    e.stopPropagation();
    setBusy(user.id);
    setNotice(null);
    try {
      if (next === 'verify') await approveAndVerify(user.id);
      else await setUserStatus(user.id, next);
      setNotice({ tone: 'green', text: t(next === 'verify' ? 'site.approvedVerified' : next === 'active' ? (user.status === 'pending' ? 'admin.approved' : 'admin.reactivated') : 'admin.suspended', { email: user.email }) });
      load();
      onChanged?.();
    } catch (err) {
      setNotice({ tone: 'red', text: errorText(err, t('admin.actionFailed')) });
    } finally {
      setBusy(null);
    }
  };

  const doExport = async () => {
    setExporting(true);
    try { await exportUsers(filters); } catch { setNotice({ tone: 'red', text: t('admin.exportFailed') }); }
    setExporting(false);
  };

  const columns = [
    { key: 'user', label: t('admin.colUser'), render: (u) => (
      <div className="min-w-[12rem]"><div className="font-semibold text-slate-900">{u.full_name || '—'}</div><div className="text-xs text-slate-500">{u.email}</div></div>) },
    { key: 'role', label: t('admin.colRole'), className: 'whitespace-nowrap', render: (u) => role(u.role) },
    { key: 'status', label: t('admin.colStatus'), render: (u) => (
      <div className="flex flex-col items-start gap-1">
        <span className={STATUS_BADGE[u.status] || 'badge-gray'}>{status(u.status)}</span>
        {u.organisation?.verified && <span className="badge-green"><BadgeCheck size={12} />{t('site.orgVerified')}</span>}
        {waitingVerification(u) && <span className="badge-amber"><Building2 size={12} />{t('site.orgWaitingShort')}</span>}
      </div>) },
    { key: 'pathway', label: t('admin.colPathway'), render: (u) => pathwayOf(u) },
    { key: 'country', label: t('common.country'), render: (u) => u.country || '—' },
    { key: 'created_at', label: t('admin.colJoined'), className: 'whitespace-nowrap', render: (u) => date(u.created_at) },
    { key: 'last_login_at', label: t('admin.colLastLogin'), className: 'whitespace-nowrap', render: (u) => date(u.last_login_at) },
    { key: 'actions', label: '', className: 'text-right whitespace-nowrap', render: (u) => (
      <div className="inline-flex items-center gap-1.5">
        {u.id === me ? <span className="text-xs text-slate-400">{t('admin.you')}</span> : (<>
          {(u.status === 'pending' || waitingVerification(u)) && ['Recruiter', 'Teacher'].includes(u.role) && u.organisation?.submitted && !u.organisation?.verified
            ? <button disabled={busy === u.id} onClick={(e) => act(e, u, 'verify')} className="btn-success btn-sm"><BadgeCheck size={14} />{t('site.approveVerify')}</button>
            : u.status === 'pending' && <button disabled={busy === u.id} onClick={(e) => act(e, u, 'active')} className="btn-success btn-sm"><UserCheck size={14} />{t('admin.approve')}</button>}
          {u.status === 'suspended' && <button disabled={busy === u.id} onClick={(e) => act(e, u, 'active')} className="btn-secondary btn-sm"><CheckCircle2 size={14} />{t('admin.reactivate')}</button>}
          {u.status === 'active' && u.role !== 'Admin' && <button disabled={busy === u.id} onClick={(e) => act(e, u, 'suspended')} className="btn-secondary btn-sm"><Ban size={14} />{t('admin.suspend')}</button>}
        </>)}
        <ChevronRight size={16} className="text-slate-300" />
      </div>) },
  ];

  return (
    <>
      <Panel title={t('admin.usersCount', { n: data.total })} right={
        <div className="flex flex-wrap gap-2">
          <button onClick={() => setFilter('status', 'pending')} className="btn-secondary btn-sm"><Clock size={14} />{t('admin.showPending')}</button>
          <button onClick={doExport} disabled={exporting} className="btn-secondary btn-sm"><Download size={14} />{t('admin.exportCsv')}</button>
          <button onClick={() => setCreating(true)} className="btn-primary btn-sm"><UserPlus size={14} />{t('admin.createAccount')}</button>
        </div>}>
        <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_auto_auto_auto]">
          <div className="relative">
            <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
            <input className="input pl-10" placeholder={t('admin.searchUsers')} value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <select className="input" value={filters.role} onChange={(e) => setFilter('role', e.target.value)} aria-label={t('admin.colRole')}>
            <option value="">{t('admin.allRoles')}</option>{ROLES.map((r) => <option key={r} value={r}>{role(r)}</option>)}
          </select>
          <select className="input" value={filters.status} onChange={(e) => setFilter('status', e.target.value)} aria-label={t('admin.colStatus')}>
            <option value="">{t('admin.allStatuses')}</option>
            {['active', 'pending', 'suspended'].map((s) => <option key={s} value={s}>{status(s)}</option>)}
          </select>
          <select className="input" value={filters.verification || ''} onChange={(e) => setFilter('verification', e.target.value)} aria-label={t('site.verification')}>
            <option value="">{t('site.anyVerification')}</option>
            <option value="waiting">{t('site.orgWaitingShort')}</option>
          </select>
        </div>
        {notice && <Notice tone={notice.tone} onClose={() => setNotice(null)}>{notice.text}</Notice>}
        <Table columns={columns} rows={data.users} onRowClick={(u) => onOpenUser(u.id)} empty={t('admin.noUsers')} />
        <Pager page={page} pages={Math.max(1, Math.ceil(data.total / PER_PAGE))} onPage={setPage} />
      </Panel>
      {creating && (
        <CreateUserModal onClose={() => setCreating(false)}
          onCreated={() => { load(); onChanged?.(); }} />
      )}
    </>
  );
}
