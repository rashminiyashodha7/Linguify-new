import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Check, GraduationCap, School, Briefcase, Loader2, FlaskConical, PauseCircle } from 'lucide-react';
import { fetchPlans, startCheckout, redirectToPayHere } from '../../api/billing';
import PublicLayout from '../../components/PublicLayout';
import Photo from '../../components/Photo';
import { IMAGES } from '../../assets/images';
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

// Rupees for Sri Lanka, US dollars for everyone else: chosen from the account's country (or the device's time
// zone when signed out), and kept on this device when the visitor switches
function defaultCurrency(user) {
  try { const saved = localStorage.getItem('linguify.currency'); if (saved === 'LKR' || saved === 'USD') return saved; } catch { /* blocked */ }
  if (user?.country) return user.country === 'Sri Lanka' ? 'LKR' : 'USD';
  try { return Intl.DateTimeFormat().resolvedOptions().timeZone === 'Asia/Colombo' ? 'LKR' : 'USD'; } catch { return 'LKR'; }
}

export default function Pricing() {
  const { t } = useI18n();
  const { user, token } = useAuth();
  const [catalogue, setCatalogue] = useState({ plans: [], mode: null });
  const [seats, setSeats] = useState(30);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState('');
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const kind = user ? roleKind(user.role) : null;
  const myAudience = kind === 'admin' ? null : kind;
  const [currency, setCurrencyState] = useState(() => defaultCurrency(user));
  const setCurrency = (c) => { setCurrencyState(c); try { localStorage.setItem('linguify.currency', c); } catch { /* blocked */ } };

  useEffect(() => { fetchPlans().then((r) => setCatalogue(r.data)).catch(() => {}); }, []);

  const buy = async (plan) => {
    if (!token) { navigate('/register'); return; }
    setBusy(plan.code);
    setError('');
    try {
      const res = await startCheckout(plan.code, plan.code === 'institution' ? seats : 1, user?.email, currency);
      if (res.data.checkout_url) {
        // demonstration: Linguify's own checkout page, where no money moves
        navigate(res.data.checkout_url);
      } else {
        redirectToPayHere(res.data.payhere);   // PayHere's checkout (its sandbox in the demonstration)
      }
    } catch (err) {
      setError(err.response?.data?.error || t('pricing.failed'));
      setBusy(null);
    }
  };

  const price = (plan) => (plan.price === 0 ? t('pricing.free') : (
    <>{currency === 'USD' ? `US$ ${Number(plan.price_usd).toFixed(2)}` : `LKR ${plan.price.toLocaleString('en-LK')}`}
      <span className="text-base font-medium text-slate-500"> {t(BILLING_KEY[plan.billing] || '')}</span></>
  ));
  const other = (plan) => (plan.price === 0 ? null : currency === 'USD'
    ? `≈ LKR ${plan.price.toLocaleString('en-LK')}` : `≈ US$ ${Number(plan.price_usd).toFixed(2)}`);

  return (
    <PublicLayout>
      <section className="relative overflow-hidden bg-brand-deep text-white">
        <Photo img={IMAGES.pricingHandshake} decorative eager className="absolute inset-0" />
        <div className="absolute inset-0 bg-photo-deep" aria-hidden="true" />
        <div className="container-page relative py-20 text-center">
          <div className="text-xs font-semibold uppercase tracking-[.14em] text-brand-200">{t('nav.pricing')}</div>
          <h1 className="mt-2 text-4xl sm:text-5xl font-bold">{t('pricing.title')}</h1>
          <p className="mt-4 text-lg text-brand-100 max-w-2xl mx-auto">{t('pricing.subtitle')}</p>
          {params.get('cancelled') && <p className="mt-4 inline-block rounded-lg bg-amber-400/20 px-3 py-1 text-amber-100">{t('pricing.cancelled')}</p>}
          {catalogue.mode === 'off' && (
            <p className="mx-auto mt-5 flex max-w-xl items-start gap-2 rounded-xl bg-white/15 px-4 py-3 text-left text-sm text-white">
              <PauseCircle size={18} className="mt-0.5 shrink-0" />{t('pay.offBanner')}</p>
          )}
          {catalogue.mode === 'demo' && (
            <p className="mx-auto mt-5 flex max-w-xl items-start gap-2 rounded-xl bg-amber-400/25 px-4 py-3 text-left text-sm text-amber-50">
              <FlaskConical size={18} className="mt-0.5 shrink-0" />{t(catalogue.gateway === 'payhere_sandbox' ? 'pay.demoBannerSandbox' : 'pay.demoBanner')}</p>
          )}
          {error && <p className="mt-4 inline-block rounded-lg bg-red-500/20 px-3 py-1 text-red-100">{error}</p>}
        </div>
      </section>

      <div className="container-page pb-20">
        <div className="mt-10 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-500">{t('site.currencyNote', { rate: catalogue.usd_rate || 300 })}</p>
          <div className="inline-flex rounded-lg border border-slate-300 bg-white p-0.5" role="radiogroup" aria-label={t('site.currency')}>
            {[['LKR', t('site.lkr')], ['USD', t('site.usd')]].map(([c, label]) => (
              <button key={c} type="button" role="radio" aria-checked={currency === c} onClick={() => setCurrency(c)}
                className={`rounded-md px-3.5 py-1.5 text-sm font-semibold transition-colors ${currency === c ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900' : 'text-slate-600 hover:text-slate-900'}`}>{label}</button>
            ))}
          </div>
        </div>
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
                    <div key={plan.code} className={`card relative flex flex-col p-6 ${popular ? 'ring-2 ring-brand-600' : ''}`}>
                      {popular && <span className="absolute -top-3 left-6 badge bg-brand-600 text-white">{t('pricing.popular')}</span>}
                      <h3 className="text-lg font-bold text-slate-900">{plan.name}</h3>
                      <p className="mt-3 text-3xl font-bold tracking-tight text-slate-900">{price(plan)}</p>
                      {other(plan) && <p className="mt-1 text-xs text-slate-400">{other(plan)}</p>}
                      <ul className="mt-5 flex-1 space-y-2.5 text-sm text-slate-600">
                        {plan.features.map((f) => <li key={f} className="flex gap-2"><Check size={17} className="mt-0.5 shrink-0 text-emerald-500" />{f}</li>)}
                      </ul>
                      {plan.code === 'institution' && (
                        <label className="mt-5 flex items-center justify-between gap-2 text-sm text-slate-600">{t('pricing.learnersLabel')}
                          <input type="number" min={plan.min_seats} value={seats} onChange={(e) => setSeats(e.target.value)} className="input !w-24 !py-1.5" />
                        </label>
                      )}
                      {plan.price > 0 && catalogue.mode === 'off' ? (
                        <button disabled className="btn-secondary mt-6 w-full">{t('pay.freeInPilot')}</button>
                      ) : plan.price > 0 ? (
                        <button disabled={busy === plan.code || wrongAudience || !catalogue.mode} onClick={() => buy(plan)}
                          className={`${popular ? 'btn-primary' : 'btn-secondary'} mt-6 w-full`}>
                          {busy === plan.code ? <><Loader2 size={16} className="animate-spin" />{t('pricing.opening')}</> : t(catalogue.mode === 'demo' ? 'pay.chooseDemo' : 'pricing.choose')}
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
