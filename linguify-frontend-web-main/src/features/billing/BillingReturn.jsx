import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Loader2, AlertCircle } from 'lucide-react';
import { fetchOrder } from '../../api/billing';
import AppShell from '../../components/AppShell';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import { homeFor } from '../../utils/roles';
import { money } from './DemoCheckout';

// PayHere returns the browser here; the order becomes "paid" only after PayHere's server notification arrives
export default function BillingReturn() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [order, setOrder] = useState(null);
  const orderId = params.get('order');

  useEffect(() => {
    let tries = 0;
    const poll = async () => {
      try {
        const res = await fetchOrder(orderId);
        setOrder(res.data);
        if (res.data.status === 'pending' && tries++ < 10) setTimeout(poll, 3000);
      } catch {
        setOrder({ status: 'unknown' });
      }
    };
    if (orderId) poll();
  }, [orderId]);

  return (
    <AppShell>
      <div className="mx-auto max-w-md card p-10 text-center space-y-4">
        {!order || order.status === 'pending' ? (
          <><Loader2 className="mx-auto animate-spin text-brand-600" size={48} /><h1 className="text-xl font-bold">{t('pricing.confirming')}</h1></>
        ) : order.status === 'paid' ? (
          <><CheckCircle2 className="mx-auto text-emerald-500" size={52} /><h1 className="text-2xl font-bold">{t('pricing.active')}</h1>
            <p className="text-sm text-slate-500">{order.order_id} · {money(order.amount, order.currency)}</p>
            {order.order_id?.startsWith('DMO') && <p className="badge-amber">{t('pay.demoPaid')}</p>}</>
        ) : (
          <><AlertCircle className="mx-auto text-amber-500" size={48} /><h1 className="text-xl font-bold">{t('pricing.notCompleted')}</h1>
            <p className="text-sm text-slate-500">{t('pricing.notCharged', { status: order.status })}</p></>
        )}
        <Link to={homeFor(user?.role)} className="btn-primary">{t('common.continue')}</Link>
      </div>
    </AppShell>
  );
}
