import React, { useCallback, useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import {
  LayoutDashboard, Users, CreditCard, ShieldCheck, Activity, RefreshCw, Search, CheckCircle2, Ban, Trash2,
  UserCheck, Clock, Mic, AlertTriangle, Server, Sparkles, School, Banknote,
} from 'lucide-react';
import AppShell, { PageHeader } from '../../components/AppShell';
import { fetchOverview, fetchPayments, fetchUsers, setUserStatus, eraseUser } from '../../api/admin';
import { useAuth } from '../../context/AuthContext';

const TABS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'users', label: 'Users & approvals', icon: Users },
  { id: 'payments', label: 'Payments', icon: CreditCard },
  { id: 'quality', label: 'Assessment quality', icon: ShieldCheck },
  { id: 'system', label: 'System health', icon: Server },
];
const ROLES = ['School Student', 'University Student', 'Working Professional', 'Teacher', 'Recruiter', 'Admin'];
const STATUS_BADGE = { active: 'badge-green', pending: 'badge-amber', suspended: 'badge-red' };
const lkr = (n) => `LKR ${Number(n || 0).toLocaleString('en-LK')}`;
const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString() : '—');

function Stat({ icon: Icon, label, value, hint, tone = 'brand' }) {
  const tones = { brand: 'bg-brand-50 text-brand-600', green: 'bg-emerald-50 text-emerald-600', amber: 'bg-amber-50 text-amber-600',
                  red: 'bg-red-50 text-red-600', violet: 'bg-violet-50 text-violet-600' };
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-slate-500">{label}</span>
        <span className={`grid h-9 w-9 place-items-center rounded-xl ${tones[tone]}`}><Icon size={18} /></span>
      </div>
      <div className="mt-3 text-3xl font-extrabold text-slate-900">{value ?? '—'}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

function Panel({ title, children, right }) {
  return (
    <div className="card card-pad">
      <div className="mb-4 flex items-center justify-between gap-3"><h2 className="section-title">{title}</h2>{right}</div>
      {children}
    </div>
  );
}

function Overview({ data }) {
  const u = data.users || {}, l = data.learning || {}, b = data.billing || {}, q = data.questions || {};
  const levels = Object.entries(l.level_distribution || {}).map(([level, n]) => ({ level, learners: n }));
  return (
    <div className="space-y-6">
      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-5">
        <Stat icon={Users} label="Registered users" value={u.total_users} hint={`${u.active_7d ?? 0} active in the last 7 days`} />
        <Stat icon={Clock} label="Awaiting approval" value={u.by_status?.pending || 0} hint="Teacher and recruiter accounts" tone="amber" />
        <Stat icon={Mic} label="Assessments" value={l.assessments} hint={`${l.answers_30d ?? 0} answers scored in 30 days`} tone="violet" />
        <Stat icon={Banknote} label="Revenue (30 days)" value={lkr(b.revenue_30d)} hint={`${lkr(b.revenue_total)} in total · ${b.demo_orders || 0} demo orders`} tone="green" />
      </div>
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <Panel title="Answers scored per day (30 days)">
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={l.per_day_30d || []} margin={{ left: -20 }}>
                  <CartesianGrid stroke="#f1f5f9" vertical={false} />
                  <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
                  <Tooltip contentStyle={{ borderRadius: 12 }} />
                  <Bar dataKey="answers" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Panel>
        </div>
        <Panel title="Users by role">
          <ul className="space-y-2.5">
            {Object.entries(u.by_role || {}).map(([role, n]) => (
              <li key={role} className="flex items-center justify-between text-sm">
                <span className="text-slate-600">{role}</span><span className="font-bold text-slate-900">{n}</span>
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-slate-100 pt-4">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">Interface language</div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(u.by_language || {}).map(([k, n]) => <span key={k} className="badge-gray">{({ en: 'English', si: 'සිංහල', ta: 'தமிழ்' })[k] || k}: {n}</span>)}
            </div>
          </div>
        </Panel>
      </div>
      <div className="grid lg:grid-cols-3 gap-6">
        <Panel title="Learners by current CEFR level">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={levels} margin={{ left: -20 }}>
                <XAxis dataKey="level" stroke="#94a3b8" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ borderRadius: 12 }} />
                <Bar dataKey="learners" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panel>
        <Panel title="Countries">
          <ul className="space-y-2 text-sm">
            {(u.by_country || []).map((c) => (
              <li key={c.country} className="flex justify-between"><span className="text-slate-600">{c.country}</span><span className="font-semibold">{c.users}</span></li>
            ))}
          </ul>
        </Panel>
        <Panel title="Classes and subscriptions">
          <ul className="space-y-2 text-sm">
            <li className="flex justify-between"><span className="text-slate-600">Classrooms</span><span className="font-semibold">{data.classes?.classrooms}</span></li>
            <li className="flex justify-between"><span className="text-slate-600">Student messages (unanswered)</span><span className="font-semibold">{data.classes?.messages} ({data.classes?.unanswered})</span></li>
            {Object.entries(b.active_subscriptions || {}).map(([plan, n]) => (
              <li key={plan} className="flex justify-between"><span className="text-slate-600">{plan}</span><span className="font-semibold">{n}</span></li>
            ))}
            <li className="flex justify-between"><span className="text-slate-600">Question tasks generated</span><span className="font-semibold">{q.tasks ?? '—'}</span></li>
          </ul>
        </Panel>
      </div>
    </div>
  );
}

function UsersTab({ me }) {
  const [filters, setFilters] = useState({ q: '', role: '', status: '' });
  const [data, setData] = useState({ users: [], total: 0 });
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(null);
  const [message, setMessage] = useState('');

  const load = useCallback(() => {
    fetchUsers({ ...filters, page, per_page: 20 }).then((r) => setData(r.data)).catch(() => setMessage('Could not load users.'));
  }, [filters, page]);
  useEffect(() => { load(); }, [load]);

  const act = async (user, action) => {
    if (action === 'erase' && !window.confirm(`Permanently erase ${user.email} and all of their data (scores, sessions, classes, messages)? This cannot be undone.`)) return;
    setBusy(user.id);
    setMessage('');
    try {
      if (action === 'erase') {
        await eraseUser(user.id);
        setMessage(`${user.email} and their data were erased.`);
      } else {
        await setUserStatus(user.id, action);
        setMessage(`${user.email} is now ${action}.`);
      }
      load();
    } catch (e) {
      setMessage(e.response?.data?.error || 'The action failed.');
    } finally {
      setBusy(null);
    }
  };

  const pages = Math.max(1, Math.ceil(data.total / 20));
  return (
    <Panel title={`Users (${data.total})`} right={
      <button onClick={() => { setFilters({ ...filters, status: 'pending' }); setPage(1); }} className="btn-secondary btn-sm"><Clock size={14} />Show pending approvals</button>}>
      <div className="mb-4 grid sm:grid-cols-[1fr_auto_auto] gap-3">
        <div className="relative">
          <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
          <input className="input pl-10" placeholder="Search by name or email" value={filters.q}
            onChange={(e) => { setFilters({ ...filters, q: e.target.value }); setPage(1); }} />
        </div>
        <select className="input" value={filters.role} onChange={(e) => { setFilters({ ...filters, role: e.target.value }); setPage(1); }}>
          <option value="">All roles</option>{ROLES.map((r) => <option key={r}>{r}</option>)}
        </select>
        <select className="input" value={filters.status} onChange={(e) => { setFilters({ ...filters, status: e.target.value }); setPage(1); }}>
          <option value="">All statuses</option><option value="active">Active</option><option value="pending">Pending</option><option value="suspended">Suspended</option>
        </select>
      </div>
      {message && <p className="mb-3 rounded-xl bg-brand-50 p-3 text-sm text-brand-800">{message}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-3 pr-4">User</th><th className="py-3 pr-4">Role</th><th className="py-3 pr-4">Status</th>
              <th className="py-3 pr-4">Country</th><th className="py-3 pr-4">Joined</th><th className="py-3 pr-4">Last login</th><th className="py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {data.users.map((u) => (
              <tr key={u.id} className="hover:bg-slate-50">
                <td className="py-3 pr-4"><div className="font-semibold text-slate-900">{u.full_name || '—'}</div><div className="text-xs text-slate-500">{u.email}</div></td>
                <td className="py-3 pr-4 whitespace-nowrap">{u.role}</td>
                <td className="py-3 pr-4"><span className={STATUS_BADGE[u.status] || 'badge-gray'}>{u.status}</span></td>
                <td className="py-3 pr-4">{u.country || '—'}</td>
                <td className="py-3 pr-4 whitespace-nowrap">{fmtDate(u.created_at)}</td>
                <td className="py-3 pr-4 whitespace-nowrap">{fmtDate(u.last_login_at)}</td>
                <td className="py-3 text-right whitespace-nowrap">
                  {u.id === me ? <span className="text-xs text-slate-400">You</span> : (
                    <div className="inline-flex gap-1.5">
                      {u.status === 'pending' && <button disabled={busy === u.id} onClick={() => act(u, 'active')} className="btn-success btn-sm"><UserCheck size={14} />Approve</button>}
                      {u.status === 'suspended' && <button disabled={busy === u.id} onClick={() => act(u, 'active')} className="btn-secondary btn-sm"><CheckCircle2 size={14} />Reactivate</button>}
                      {u.status === 'active' && u.role !== 'Admin' && <button disabled={busy === u.id} onClick={() => act(u, 'suspended')} className="btn-secondary btn-sm"><Ban size={14} />Suspend</button>}
                      {u.role !== 'Admin' && <button disabled={busy === u.id} onClick={() => act(u, 'erase')} className="btn-sm btn bg-red-50 text-red-700 hover:bg-red-100" title="Right to erasure (PDPA)"><Trash2 size={14} />Erase</button>}
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {data.users.length === 0 && <p className="py-10 text-center text-sm text-slate-500">No users match.</p>}
      </div>
      <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
        <span>Page {page} of {pages}</span>
        <div className="flex gap-2">
          <button disabled={page <= 1} onClick={() => setPage(page - 1)} className="btn-secondary btn-sm">Previous</button>
          <button disabled={page >= pages} onClick={() => setPage(page + 1)} className="btn-secondary btn-sm">Next</button>
        </div>
      </div>
    </Panel>
  );
}

function PaymentsTab() {
  const [rows, setRows] = useState(null);
  useEffect(() => { fetchPayments().then((r) => setRows(r.data.payments)).catch(() => setRows([])); }, []);
  return (
    <Panel title="Payments (latest 200)">
      {!rows ? <p className="text-sm text-slate-500">Loading…</p> : rows.length === 0 ? <p className="py-8 text-center text-sm text-slate-500">No payments yet.</p> : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-200 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
              <th className="py-3 pr-4">Order</th><th className="py-3 pr-4">Customer</th><th className="py-3 pr-4">Plan</th>
              <th className="py-3 pr-4 text-right">Amount</th><th className="py-3 pr-4">Status</th><th className="py-3">Date</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((p) => (
                <tr key={p.order_id}>
                  <td className="py-3 pr-4 font-mono text-xs">{p.order_id}</td>
                  <td className="py-3 pr-4">{p.email}</td>
                  <td className="py-3 pr-4">{p.plan_name}{p.seats > 1 ? ` × ${p.seats}` : ''}</td>
                  <td className="py-3 pr-4 text-right font-semibold">{lkr(p.amount)}</td>
                  <td className="py-3 pr-4"><span className={p.status === 'paid' ? 'badge-green' : p.status === 'pending' ? 'badge-amber' : 'badge-red'}>{p.status}</span></td>
                  <td className="py-3 whitespace-nowrap">{fmtDate(p.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

const FLAG_TEXT = { scorer_disagreement: 'Scoring runs disagreed', unverified_quote: 'Unverified feedback quote',
  possible_injection: 'Possible instruction injection', validation_unverified: 'Validation could not decide',
  off_topic: 'Off topic', capped_short_response: 'Short answer cap' };

function QualityTab({ data }) {
  const l = data.learning || {}, q = data.questions || {};
  const gates = Object.entries(q.gate_failures || {});
  return (
    <div className="space-y-6">
      <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-5">
        <Stat icon={AlertTriangle} label="Waiting for teacher review" value={l.pending_review} tone="amber" />
        <Stat icon={UserCheck} label="Teacher-reviewed answers" value={l.teacher_reviewed} tone="green" />
        <Stat icon={Activity} label="Mean scorer spread" value={l.mean_run_spread} hint="Disagreement between the 3 scoring runs" tone="violet" />
        <Stat icon={Sparkles} label="Bank fallback" value={q.tasks ? `${Math.round((q.bank_fallback / q.tasks) * 100)}%` : '—'} hint={`${q.generated ?? 0} generated · ${q.bank_fallback ?? 0} from the banks`} />
      </div>
      <div className="grid lg:grid-cols-2 gap-6">
        <Panel title="Flags raised by the scoring pipeline">
          {Object.keys(l.flags || {}).length === 0 ? <p className="text-sm text-slate-500">No flags yet.</p> : (
            <ul className="space-y-2 text-sm">
              {Object.entries(l.flags).map(([f, n]) => <li key={f} className="flex justify-between"><span className="text-slate-600">{FLAG_TEXT[f] || f}</span><span className="font-semibold">{n}</span></li>)}
            </ul>
          )}
        </Panel>
        <Panel title="Question gate failures (generation attempts)">
          <p className="mb-3 text-xs text-slate-500">{q.attempts ?? 0} attempts, {q.unparseable ?? 0} unparseable. Each failed gate triggers a new attempt; after three, a bank question is used.</p>
          <ul className="space-y-2 text-sm">
            {gates.map(([g, n]) => <li key={g} className="flex justify-between"><span className="text-slate-600">{g.replace('_', ' ')}</span><span className="font-semibold">{n}</span></li>)}
          </ul>
        </Panel>
      </div>
    </div>
  );
}

function SystemTab({ data }) {
  return (
    <Panel title="Services" right={<span className="text-xs text-slate-400">Checked {new Date(data.generated_at).toLocaleTimeString()}</span>}>
      <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {Object.entries(data.health || {}).map(([name, state]) => (
          <div key={name} className="flex items-center justify-between rounded-xl border border-slate-200 p-4">
            <span className="flex items-center gap-2 font-semibold capitalize text-slate-800"><Server size={16} className="text-slate-400" />{name}</span>
            <span className={state === 'up' ? 'badge-green' : 'badge-red'}>{state}</span>
          </div>
        ))}
      </div>
      <p className="mt-4 text-xs text-slate-500">Logs: <code>Linguify new\hosting\logs</code>. Full research reports: <code>tools\research</code>.</p>
    </Panel>
  );
}

export default function AdminDashboard() {
  const { user } = useAuth();
  const [tab, setTab] = useState('overview');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setError('');
    fetchOverview().then((r) => setData(r.data)).catch(() => setError('Could not load the overview.'));
  }, []);
  useEffect(() => { load(); }, [load]);

  return (
    <AppShell wide>
      <PageHeader eyebrow="Administration" title="Admin console"
        subtitle="Approve staff accounts, manage users, follow usage, revenue and assessment quality."
        actions={<button onClick={load} className="btn-secondary"><RefreshCw size={16} />Refresh</button>} />
      <div className="grid lg:grid-cols-[15rem_1fr] gap-6">
        <nav className="card p-2 h-fit lg:sticky lg:top-24" aria-label="Admin sections">
          {TABS.map(({ id, label, icon: Icon }) => (
            <button key={id} onClick={() => setTab(id)}
              className={`flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                tab === id ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-50'}`}>
              <Icon size={17} />{label}
              {id === 'users' && data?.users?.by_status?.pending > 0 && <span className="ml-auto badge-amber">{data.users.by_status.pending}</span>}
            </button>
          ))}
          <div className="mt-2 border-t border-slate-100 p-3 text-xs text-slate-400 flex items-center gap-2"><School size={14} />Linguify operations</div>
        </nav>
        <div>
          {error && <p className="card p-4 text-red-600">{error}</p>}
          {!data && !error && <div className="card h-64 animate-pulse bg-slate-100" />}
          {data && tab === 'overview' && <Overview data={data} />}
          {tab === 'users' && <UsersTab me={user?.id} />}
          {tab === 'payments' && <PaymentsTab />}
          {data && tab === 'quality' && <QualityTab data={data} />}
          {data && tab === 'system' && <SystemTab data={data} />}
        </div>
      </div>
    </AppShell>
  );
}
