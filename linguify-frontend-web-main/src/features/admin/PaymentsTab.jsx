import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { fetchPayments, exportPayments } from '../../api/admin';
import { Panel, Table, Segmented, Notice, Loading, useFormat, PAYMENT_BADGE } from './ui';

export default function PaymentsTab({ onOpenUser }) {
  const { t, date, lkr, money, status: statusLabel } = useFormat();
  const [status, setStatus] = useState('');
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    setRows(null);
    fetchPayments(status ? { status } : undefined).then((r) => setRows(r.data.payments)).catch(() => { setRows([]); setError(t('admin.loadFailed')); });
  }, [status, t]);

  const doExport = async () => {
    try { await exportPayments(status ? { status } : undefined); } catch { setError(t('admin.exportFailed')); }
  };
  const total = (rows || []).filter((p) => p.status === 'paid').reduce((s, p) => s + (String(p.currency).toUpperCase() === 'USD' ? p.amount * 300 : p.amount), 0);

  return (
    <Panel title={t('admin.paymentsTitle')} right={
      <div className="flex flex-wrap items-center gap-2">
        <Segmented value={status} onChange={setStatus} options={[
          { value: '', label: t('admin.all') }, { value: 'paid', label: statusLabel('paid') },
          { value: 'pending', label: statusLabel('pending') }, { value: 'failed', label: statusLabel('failed') },
        ]} />
        <button onClick={doExport} className="btn-secondary btn-sm"><Download size={14} />{t('admin.exportCsv')}</button>
      </div>}>
      <Notice tone="red" onClose={() => setError('')}>{error}</Notice>
      {!rows ? <Loading /> : (
        <>
          {rows.length > 0 && <p className="mb-3 text-sm text-slate-500">{t('admin.paymentsSummary', { n: rows.length, total: lkr(total) })}</p>}
          <Table rows={rows} rowKey="order_id" empty={t('admin.noPayments')}
            onRowClick={(p) => p.user_id && p.user_id !== 'erased' && onOpenUser(p.user_id)} columns={[
              { key: 'order_id', label: t('admin.colOrder'), render: (p) => <span className="font-mono text-xs">{p.order_id}</span> },
              { key: 'email', label: t('admin.colCustomer'), render: (p) => p.email },
              { key: 'plan', label: t('admin.colPlan'), render: (p) => <>{p.plan_name}{p.seats > 1 ? ` × ${p.seats}` : ''}</> },
              { key: 'amount', label: t('admin.colAmount'), className: 'text-right whitespace-nowrap font-semibold', render: (p) => money(p.amount, p.currency) },
              { key: 'method', label: t('admin.colMethod'), render: (p) => (p.method === 'DEMO' ? <span className="badge-amber">{t('admin.demo')}</span> : p.method || '—') },
              { key: 'status', label: t('admin.colStatus'), render: (p) => <span className={PAYMENT_BADGE[p.status] || 'badge-red'}>{statusLabel(p.status)}</span> },
              { key: 'created_at', label: t('admin.colDate'), className: 'whitespace-nowrap', render: (p) => date(p.created_at) },
            ]} />
        </>
      )}
    </Panel>
  );
}
