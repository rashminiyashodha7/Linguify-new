import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Check, GraduationCap, School, Briefcase, Loader2 } from 'lucide-react';
import { fetchPlans, startCheckout, redirectToPayHere, completeDemoOrder } from '../../api/billing';
import PublicLayout from '../../components/PublicLayout';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import { roleKind } from '../../utils/roles';

const GROUPS = [
  { audience: 'learner', key: 'pricing.learners', icon: GraduationCap },
  { audience: 'teacher', key: 'pricing.schools', icon: School },
  { audience: 'recruiter', key: 'pricing.recruiters', icon: Briefcase },
];
const BILLING_KEY = { monthly: 'pricing.perMonth', annual: 'pricing.perYear', 'one-off': 'pricing.once',
                      'per learner per month': 'pricing.perLearner' };

export default function Pricing() {
  const { t } = useI18n();
  const { user, token } = useAuth();
  const [catalogue, setCatalogue] = useState({ plans: [], dev_mode: false });
  const [seats, setSeats] = useState(30);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState('');
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const kind = user ? roleKind(user.role) : null;
  const myAudience = kind === 'admin' ? null : kind;

  useEffect(() => { fetchPlans().then((r) => setCatalogue(r.data)).catch(() => {}); }, []);

  const buy = async (plan) => {
    if (!token) { navigate('/register'); return; }
    setBusy(plan.code);
    setError('');
    try {
      const res = await startCheckout(plan.code, plan.code === 'institution' ? seats : 1, user?.email);
      if (res.data.dev_mode && !res.data.payhere.fields.merchant_id) {
        // Demonstration mode: no merchant account is configured, so the order is completed without payment
        await completeDemoOrder(res.data.order_id);
        navigate(`/billing/return?order=${res.data.order_id}`);
      } else {
        redirectToPayHere(res.data.payhere);
      }
    } catch (err) {
      setError(err.response?.data?.error || t('pricing.failed'));
      setBusy(null);
    }
  };

  const price = (plan) => (plan.price === 0 ? t('pricing.free') : (
    <>LKR {plan.price.toLocaleString('en-LK')}<span className="text-base font-medium text-slate-500"> {t(BILLING_KEY[plan.billing] || '')}</span></>
  ));

  return (
    <PublicLayout>
      <section className="bg-gradient-to-b from-brand-50 to-white">
        <div className="container-page py-16 text-center">
          <div className="eyebrow">{t('nav.pricing')}</div>
          <h1 className="mt-2 text-4xl sm:text-5xl font-extrabold text-slate-900">{t('pricing.title')}</h1>
          <p className="mt-4 text-lg text-slate-600 max-w-2xl mx-auto">{t('pricing.subtitle')}</p>
          {params.get('cancelled') && <p className="mt-4 text-amber-700">{t('pricing.cancelled')}</p>}
          {catalogue.dev_mode && <p className="mt-3 inline-block badge-amber">{t('pricing.demo')}</p>}
          {error && <p className="mt-4 text-red-600">{error}</p>}
        </div>
      </section>

      <div className="container-page pb-20">
        {GROUPS.map(({ audience, key, icon: Icon }) => {
          const plans = catalogue.plans.filter((p) => p.audience === audience);
          if (!plans.length) return null;
          return (
            <section key={audience} className="mt-12">
              <h2 className="flex items-center gap-2.5 text-xl font-bold text-slate-900"><Icon size={22} className="text-brand-600" />{t(key)}</h2>
              <div className="mt-5 grid md:grid-cols-2 xl:grid-cols-4 gap-5">
                {plans.map((plan) => {
                  const popular = plan.code === 'plus_monthly';
                  const wrongAudience = myAudience && myAudience !== audience;
                  return (
                    <div key={plan.code} className={`card relative flex flex-col p-6 ${popular ? 'ring-2 ring-brand-600 shadow-lift' : ''}`}>
                      {popular && <span className="absolute -top-3 left-6 badge bg-brand-600 text-white">{t('pricing.popular')}</span>}
                      <h3 className="text-lg font-bold text-slate-900">{plan.name}</h3>
                      <p className="mt-3 text-3xl font-extrabold text-slate-900">{price(plan)}</p>
                      <ul className="mt-5 flex-1 space-y-2.5 text-sm text-slate-600">
                        {plan.features.map((f) => <li key={f} className="flex gap-2"><Check size={17} className="mt-0.5 shrink-0 text-emerald-500" />{f}</li>)}
                      </ul>
                      {plan.code === 'institution' && (
                        <label className="mt-5 flex items-center justify-between gap-2 text-sm text-slate-600">{t('pricing.learnersLabel')}
                          <input type="number" min={plan.min_seats} value={seats} onChange={(e) => setSeats(e.target.value)} className="input !w-24 !py-1.5" />
                        </label>
                      )}
                      {plan.price > 0 ? (
                        <button disabled={busy === plan.code || wrongAudience} onClick={() => buy(plan)}
                          className={`${popular ? 'btn-primary' : 'btn-secondary'} mt-6 w-full`}>
                          {busy === plan.code ? <><Loader2 size={16} className="animate-spin" />{t('pricing.opening')}</> : t('pricing.choose')}
                        </button>
                      ) : (
                        <Link to={token ? '/dashboard' : '/register'} className="btn-secondary mt-6 w-full">{t('pricing.startFree')}</Link>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          );
        })}
        <p className="mt-12 text-center text-xs text-slate-500 max-w-3xl mx-auto">{t('pricing.footnote')}</p>
      </div>
    </PublicLayout>
  );
}
