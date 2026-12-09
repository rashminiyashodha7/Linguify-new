import React, { useCallback, useEffect, useState } from 'react';
import { History, Search } from 'lucide-react';
import { fetchAudit } from '../../api/admin';
import { Panel, Table, Pager, Notice, Loading, useFormat } from './ui';

export const ACTIONS = ['create_user', 'approve_user', 'suspend_user', 'reactivate_user', 'change_role', 'edit_user',
  'reset_password', 'reset_password_self', 'erase_user', 'grant_plan', 'cancel_plan', 'review_answer', 'export_users', 'export_payments'];

const ACTION_BADGE = { erase_user: 'badge-red', suspend_user: 'badge-red', cancel_plan: 'badge-red', approve_user: 'badge-green',
  reactivate_user: 'badge-green', grant_plan: 'badge-green', create_user: 'badge-brand', change_role: 'badge-amber', reset_password: 'badge-amber', reset_password_self: 'badge-amber' };

// Turns one activity-log row into a readable sentence in the chosen language
export function describeAction(r, { t, role, part }) {
  const d = r.detail || {};
  const target = r.target_email || (r.target_id ? t('admin.erasedPerson') : '');
  const changes = d.changes || {};
  switch (r.action) {
    case 'create_user': return t('admin.act.create_user', { target, role: role(d.role) });
    case 'change_role': return t('admin.act.change_role', { target, from: role(changes.role?.[0]), to: role(changes.role?.[1]) });
    case 'edit_user': return t('admin.act.edit_user', { target, fields: Object.keys(changes).map((k) => t(`admin.field.${k}`)).join(', ') });
    case 'grant_plan': return t('admin.act.grant_plan', { target, plan: d.plan, days: d.days });
    case 'cancel_plan': return t('admin.act.cancel_plan', { target, plan: d.plan });
    case 'review_answer': return t('admin.act.review_answer', { target, part: part(d.part), from: d.ai_score, to: d.score });
    case 'erase_user': return t('admin.act.erase_user', { role: role(d.role) });
    case 'export_payments': return t('admin.act.export_payments', { n: d.rows ?? '' });
    default: return t(`admin.act.${r.action}`, { target });
  }
}

export default function ActivityTab() {
  const fmt = useFormat();
  const { t, dateTime } = fmt;
  const [filters, setFilters] = useState({ action: '', q: '' });
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const id = setTimeout(() => { setFilters((f) => ({ ...f, q: query })); setPage(1); }, 300);
    return () => clearTimeout(id);
  }, [query]);

  const load = useCallback(() => {
    fetchAudit({ ...filters, page, per_page: 30 }).then((r) => { setData(r.data); setError(false); }).catch(() => setError(true));
  }, [filters, page]);
  useEffect(() => { load(); }, [load]);

  return (
    <Panel title={<span className="flex items-center gap-2"><History size={20} className="text-brand-600" />{t('admin.activityTitle')}</span>}>
      <p className="-mt-2 mb-4 text-sm text-slate-500">{t('admin.activityIntro')}</p>
      <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_auto]">
        <div className="relative">
          <Search size={16} className="absolute left-3.5 top-3 text-slate-400" />
          <input className="input pl-10" placeholder={t('admin.searchActivity')} value={query} onChange={(e) => setQuery(e.target.value)} />
        </div>
        <select className="input" value={filters.action} onChange={(e) => { setFilters((f) => ({ ...f, action: e.target.value })); setPage(1); }} aria-label={t('admin.colAction')}>
          <option value="">{t('admin.allActions')}</option>
          {ACTIONS.map((a) => <option key={a} value={a}>{t(`admin.actName.${a}`)}</option>)}
        </select>
      </div>
      {error && <Notice tone="red">{t('admin.loadFailed')}</Notice>}
      {!data ? <Loading /> : (
        <>
          <Table rows={data.entries} empty={t('admin.noActivity')} columns={[
            { key: 'created_at', label: t('admin.colWhen'), className: 'whitespace-nowrap', render: (r) => dateTime(r.created_at) },
            { key: 'action', label: t('admin.colAction'), render: (r) => <span className={ACTION_BADGE[r.action] || 'badge-gray'}>{t(`admin.actName.${r.action}`)}</span> },
            { key: 'what', label: t('admin.colWhat'), render: (r) => <span className="text-slate-700">{describeAction(r, fmt)}</span> },
            { key: 'actor', label: t('admin.colBy'), render: (r) => <span className="text-slate-500">{r.actor_email || t('admin.system')}</span> },
          ]} />
          <Pager page={page} pages={Math.max(1, Math.ceil(data.total / 30))} onPage={setPage} />
        </>
      )}
    </Panel>
  );
}
