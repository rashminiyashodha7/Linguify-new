import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { FlaskConical, ShieldCheck, ShieldX, CheckCircle2, XCircle, Loader2, Receipt, Server, Lock } from 'lucide-react';
import AppShell, { PageHeader } from '../../components/AppShell';
import { fetchDemoOrder, payDemoOrder } from '../../api/billing';
import { useI18n } from '../../i18n';

export const money = (amount, currency) => (currency === 'USD'
  ? `US$ ${Number(amount).toFixed(2)}`
  : `LKR ${Number(amount).toLocaleString('en-LK', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`);

// The four steps a real payment goes through; the demonstration runs steps 1, 3 and 4 for real and only
// simulates step 2 (the card payment), so no card details are ever asked for here.
const STEPS = ['pay.step1', 'pay.step2', 'pay.step3', 'pay.step4'];

/** Demonstration checkout (payment mode "demo", no PayHere sandbox keys). No money moves and no card details are
 *  asked for: the buttons choose what the payment gateway would report, and the server checks that report exactly
 *  as it checks a real PayHere notification. */
export default function DemoCheckout() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const orderId = params.get('order');
  const [order, setOrder] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const [result, setResult] = useState(null);

  useEffect(() => {
    fetchDemoOrder(orderId).then((r) => setOrder(r.data)).catch(() => setError(t('pay.notFound')));
  }, [orderId]);

  const send = async (outcome) => {
    setBusy(outcome); setError('');
    try {
      const r = await payDemoOrder(orderId, outcome);
      setResult(r.data);
      setOrder((o) => ({ ...o, ...r.data.order }));
    } catch (err) {
      setError(err.response?.data?.error || t('pricing.failed'));
    } finally {
      setBusy('');
    }
  };

  const paid = order?.status === 'paid';
  return (
    <AppShell>
      <PageHeader title={t('pay.title')} subtitle={t('pay.subtitle')}
        crumbs={[{ to: '/pricing', label: t('nav.plans') }, { label: t('pay.title') }]} />

      <div className="mb-6 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        <FlaskConical size={18} className="mt-0.5 shrink-0" />
        <div><strong>{t('pay.demoTitle')}</strong> {t('pay.demoText')}</div>
      </div>

      {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
      {!order && !error && <Loader2 className="mx-auto animate-spin text-brand-600" size={36} />}

      {order && (
        <div className="grid gap-6 lg:grid-cols-5">
          <section className="card p-6 lg:col-span-2 space-y-4" aria-label={t('pay.summary')}>
            <h2 className="flex items-center gap-2 font-bold text-slate-900"><Receipt size={18} className="text-slate-400" />{t('pay.summary')}</h2>
            <dl className="space-y-2.5 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-slate-500">{t('pay.plan')}</dt><dd className="text-right font-semibold text-slate-900">{order.plan_name}{order.seats > 1 ? ` × ${order.seats}` : ''}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">{t('pay.order')}</dt><dd className="break-all text-right font-mono text-xs text-slate-700">{order.order_id}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">{t('pay.status')}</dt>
                <dd><span className={paid ? 'badge-green' : order.status === 'pending' ? 'badge-gray' : 'badge-red'}>{t(`pay.st.${order.status}`)}</span></dd></div>
              <div className="flex items-baseline justify-between gap-3 border-t border-slate-100 pt-3"><dt className="font-semibold text-slate-700">{t('pay.total')}</dt>
                <dd className="text-2xl font-bold text-slate-900">{money(order.amount, order.currency)}</dd></div>
            </dl>
            <p className="flex items-start gap-2 text-xs text-slate-500"><Lock size={14} className="mt-0.5 shrink-0" />{t('pay.priceFromServer')}</p>

            {!paid ? (
              <div className="space-y-2 pt-1">
                <button className="btn-primary w-full" disabled={!!busy} onClick={() => send('paid')}>
                  {busy === 'paid' ? <Loader2 size={16} className="animate-spin" /> : <CheckCircle2 size={16} />}{t('pay.approve')}</button>
                <button className="btn-secondary w-full" disabled={!!busy} onClick={() => send('declined')}>
                  {busy === 'declined' ? <Loader2 size={16} className="animate-spin" /> : <XCircle size={16} />}{t('pay.decline')}</button>
                <button className="btn-ghost w-full !text-red-700" disabled={!!busy} onClick={() => send('tampered')}>
                  {busy === 'tampered' ? <Loader2 size={16} className="animate-spin" /> : <ShieldX size={16} />}{t('pay.tamper')}</button>
                <Link to="/pricing" className="block pt-1 text-center text-sm text-slate-500 hover:underline">{t('pay.cancel')}</Link>
              </div>
            ) : (
              <button className="btn-primary w-full" onClick={() => navigate(`/billing/return?order=${order.order_id}`)}>{t('common.continue')}</button>
            )}
          </section>

          <section className="card p-6 lg:col-span-3 space-y-5" aria-label={t('pay.howTitle')}>
            <h2 className="flex items-center gap-2 font-bold text-slate-900"><Server size={18} className="text-slate-400" />{t('pay.howTitle')}</h2>
            <ol className="space-y-3">
              {STEPS.map((k, i) => (
                <li key={k} className="flex gap-3 text-sm text-slate-600">
                  <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-brand-50 text-xs font-bold text-brand-700">{i + 1}</span>
                  <span>{t(k)}</span>
                </li>
              ))}
            </ol>

            {result && (
              <div className={`rounded-xl border p-4 text-sm ${result.accepted ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : 'border-red-200 bg-red-50 text-red-900'}`} aria-live="polite">
                <p className="flex items-start gap-2 font-semibold">
                  {result.accepted ? <ShieldCheck size={18} className="mt-0.5 shrink-0" /> : <ShieldX size={18} className="mt-0.5 shrink-0" />}
                  {t(`pay.res.${result.outcome}.${result.accepted ? 'ok' : 'no'}`)}
                </p>
                {!result.accepted && <p className="mt-1">{t(`pay.why.${result.check}`)}</p>}
                <details className="mt-3">
                  <summary className="cursor-pointer text-xs font-semibold">{t('pay.showNotice')}</summary>
                  <pre className="mt-2 overflow-x-auto rounded-lg bg-white/70 p-3 text-[11px] leading-relaxed text-slate-700">{JSON.stringify(result.sent, null, 2)}</pre>
                </details>
              </div>
            )}
          </section>
        </div>
      )}
    </AppShell>
  );
}
