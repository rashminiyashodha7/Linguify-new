import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, CheckCircle2, Mic, Target, BarChart3, Sparkles, ShieldCheck, UserCheck, Map, Languages,
  GraduationCap, School, Briefcase, FlaskConical, ChevronDown, Lock, Smartphone, Award,
} from 'lucide-react';
import PublicLayout from '../../components/PublicLayout';
import { useI18n } from '../../i18n';

// A sample result card, so visitors see what they will get
function ResultPreview() {
  const { t } = useI18n();
  const bars = [['landing.mockFluency', 72, '6.5'], ['landing.mockVocab', 78, '7.0'], ['landing.mockGrammar', 67, '6.0']];
  return (
    <div className="relative">
      <div className="absolute -inset-6 bg-brand-gradient opacity-20 blur-3xl rounded-[3rem]" aria-hidden="true" />
      <div className="relative card p-6 sm:p-7 shadow-lift">
        <div className="flex items-center justify-between">
          <span className="badge-brand"><Mic size={12} />{t('landing.mockPart')}</span>
          <span className="text-xs text-slate-400">00:01:58</span>
        </div>
        <div className="mt-5 flex items-center gap-5">
          <div className="relative h-24 w-24 shrink-0">
            <svg viewBox="0 0 36 36" className="h-24 w-24 -rotate-90">
              <circle cx="18" cy="18" r="15.5" fill="none" stroke="#eef2ff" strokeWidth="3.5" />
              <circle cx="18" cy="18" r="15.5" fill="none" stroke="url(#ring)" strokeWidth="3.5" strokeLinecap="round"
                strokeDasharray="70 100" />
              <defs><linearGradient id="ring"><stop offset="0" stopColor="#4f46e5" /><stop offset="1" stopColor="#7c3aed" /></linearGradient></defs>
            </svg>
            <div className="absolute inset-0 grid place-items-center text-center">
              <div><div className="text-2xl font-extrabold text-slate-900">6.5</div><div className="text-[10px] font-semibold text-brand-600">CEFR B2</div></div>
            </div>
          </div>
          <div className="flex-1 space-y-2.5">
            <div className="text-xs font-semibold text-slate-500">{t('landing.mockBand')}</div>
            {bars.map(([k, w, v]) => (
              <div key={k}>
                <div className="flex justify-between text-xs"><span className="text-slate-600">{t(k)}</span><span className="font-semibold text-slate-900">{v}</span></div>
                <div className="mt-1 h-1.5 rounded-full bg-slate-100"><div className="h-1.5 rounded-full bg-brand-gradient" style={{ width: `${w}%` }} /></div>
              </div>
            ))}
          </div>
        </div>
        <p className="mt-5 rounded-xl bg-slate-50 p-3.5 text-sm italic text-slate-600">{t('landing.mockFeedback')}</p>
        <div className="mt-3 flex items-center gap-2 text-sm font-medium text-emerald-700">
          <Target size={16} />{t('landing.mockNext')}
        </div>
      </div>
    </div>
  );
}

function FaqItem({ q, a }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border-b border-slate-200">
      <button className="flex w-full items-center justify-between gap-4 py-5 text-left" onClick={() => setOpen((o) => !o)}
        aria-expanded={open}>
        <span className="font-semibold text-slate-900">{q}</span>
        <ChevronDown size={18} className={`shrink-0 text-slate-400 transition ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && <p className="pb-5 -mt-1 text-slate-600 leading-relaxed">{a}</p>}
    </div>
  );
}

export default function Landing() {
  const { t } = useI18n();

  const features = [
    [Sparkles, 'landing.f1'], [BarChart3, 'landing.f2'], [UserCheck, 'landing.f3'],
    [Map, 'landing.f4'], [Languages, 'landing.f5'], [ShieldCheck, 'landing.f6'],
  ];
  const audiences = [
    [GraduationCap, 'landing.aLearners', '/register', 'from-brand-500 to-accent-500'],
    [School, 'landing.aTeachers', '/register', 'from-emerald-500 to-teal-500'],
    [Briefcase, 'landing.aRecruiters', '/register', 'from-amber-500 to-orange-500'],
  ];

  return (
    <PublicLayout>
      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 -z-10 bg-[radial-gradient(60rem_30rem_at_80%_-10%,#e0e7ff,transparent),radial-gradient(40rem_25rem_at_0%_10%,#f3e8ff,transparent)]" aria-hidden="true" />
        <div className="container-page grid lg:grid-cols-2 gap-14 items-center py-16 sm:py-24">
          <div>
            <span className="badge-brand !py-1 !px-3">{t('landing.badge')}</span>
            <h1 className="hero-title mt-6 text-4xl sm:text-5xl xl:text-6xl font-extrabold tracking-tight text-slate-900 leading-[1.08]">
              {t('landing.heroTitle')}{' '}
              <span className="bg-brand-gradient bg-clip-text text-transparent">{t('landing.heroAccent')}</span>
            </h1>
            <p className="mt-6 text-lg text-slate-600 leading-relaxed max-w-xl">{t('landing.heroText')}</p>
            <div className="mt-8 flex flex-col sm:flex-row gap-3">
              <Link to="/register" className="btn-primary btn-lg">{t('landing.ctaPrimary')}<ArrowRight size={18} /></Link>
              <a href="#teams" className="btn-secondary btn-lg">{t('landing.ctaSecondary')}</a>
            </div>
            <ul className="mt-8 grid sm:grid-cols-3 gap-3 text-sm text-slate-600">
              {[[Award, 'landing.trust1'], [Lock, 'landing.trust2'], [Smartphone, 'landing.trust3']].map(([Icon, k]) => (
                <li key={k} className="flex items-start gap-2"><Icon size={16} className="mt-0.5 shrink-0 text-brand-600" />{t(k)}</li>
              ))}
            </ul>
          </div>
          <ResultPreview />
        </div>
      </section>

      {/* Evidence from the needs survey */}
      <section className="bg-slate-950 text-white">
        <div className="container-page py-16">
          <h2 className="text-2xl sm:text-3xl font-bold text-center">{t('landing.statsTitle')}</h2>
          <div className="mt-10 grid sm:grid-cols-3 gap-6">
            {[['89%', 'landing.stat1'], ['100%', 'landing.stat2'], ['63%', 'landing.stat3']].map(([n, k]) => (
              <div key={k} className="rounded-2xl bg-white/5 ring-1 ring-white/10 p-6 text-center">
                <div className="text-4xl font-extrabold bg-gradient-to-r from-brand-300 to-accent-400 bg-clip-text text-transparent">{n}</div>
                <p className="mt-2 text-slate-300">{t(k)}</p>
              </div>
            ))}
          </div>
          <p className="mt-6 text-center text-xs text-slate-500">{t('landing.statsSource')}</p>
        </div>
      </section>

      {/* How it works */}
      <section id="how" className="container-page py-20 scroll-mt-16">
        <div className="text-center max-w-2xl mx-auto">
          <div className="eyebrow">{t('nav.how')}</div>
          <h2 className="mt-2 text-3xl sm:text-4xl font-extrabold text-slate-900">{t('landing.howTitle')}</h2>
          <p className="mt-3 text-slate-600">{t('landing.howText')}</p>
        </div>
        <ol className="mt-12 grid md:grid-cols-3 gap-6">
          {[[Target, 'landing.step1'], [Mic, 'landing.step2'], [BarChart3, 'landing.step3']].map(([Icon, k], i) => (
            <li key={k} className="card card-pad relative">
              <span className="absolute -top-3 left-6 grid h-7 w-7 place-items-center rounded-full bg-brand-600 text-xs font-bold text-white">{i + 1}</span>
              <Icon className="text-brand-600" size={26} />
              <h3 className="mt-4 text-lg font-bold text-slate-900">{t(k)}</h3>
              <p className="mt-2 text-slate-600 leading-relaxed">{t(`${k}Text`)}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* Features */}
      <section id="features" className="bg-slate-50 border-y border-slate-200 scroll-mt-16">
        <div className="container-page py-20">
          <div className="max-w-2xl">
            <div className="eyebrow">{t('nav.features')}</div>
            <h2 className="mt-2 text-3xl sm:text-4xl font-extrabold text-slate-900">{t('landing.featuresTitle')}</h2>
            <p className="mt-3 text-slate-600">{t('landing.featuresText')}</p>
          </div>
          <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map(([Icon, k]) => (
              <div key={k} className="card card-pad hover:shadow-lift transition">
                <div className="grid h-11 w-11 place-items-center rounded-xl bg-brand-50 text-brand-600"><Icon size={22} /></div>
                <h3 className="mt-4 font-bold text-slate-900">{t(k)}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{t(`${k}Text`)}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Audiences */}
      <section id="teams" className="container-page py-20 scroll-mt-16">
        <h2 className="text-3xl sm:text-4xl font-extrabold text-slate-900 text-center max-w-3xl mx-auto">{t('landing.audienceTitle')}</h2>
        <div className="mt-12 grid md:grid-cols-3 gap-6">
          {audiences.map(([Icon, k, to, grad]) => (
            <div key={k} className="card overflow-hidden flex flex-col">
              <div className={`h-2 bg-gradient-to-r ${grad}`} />
              <div className="p-6 flex-1 flex flex-col">
                <Icon size={28} className="text-slate-800" />
                <h3 className="mt-4 text-xl font-bold text-slate-900">{t(k)}</h3>
                <p className="mt-2 text-slate-600 leading-relaxed flex-1">{t(`${k}Text`)}</p>
                <Link to={to} className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:text-brand-800">
                  {t('common.getStarted')}<ArrowRight size={16} />
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Research */}
      <section className="bg-gradient-to-br from-brand-950 via-brand-900 to-accent-600 text-white">
        <div className="container-page py-20 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <FlaskConical size={30} className="text-brand-200" />
            <h2 className="mt-4 text-3xl sm:text-4xl font-extrabold">{t('landing.researchTitle')}</h2>
            <p className="mt-4 text-brand-100 leading-relaxed">{t('landing.researchText')}</p>
          </div>
          <ul className="grid gap-3">
            {['landing.r1', 'landing.r2', 'landing.r3', 'landing.r4'].map((k) => (
              <li key={k} className="flex items-start gap-3 rounded-2xl bg-white/10 ring-1 ring-white/15 p-4">
                <CheckCircle2 size={20} className="mt-0.5 shrink-0 text-emerald-300" /><span>{t(k)}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Pricing teaser */}
      <section className="container-page py-20">
        <div className="card p-8 sm:p-12 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8">
          <div className="max-w-2xl">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">{t('landing.pricingTitle')}</h2>
            <p className="mt-3 text-slate-600">{t('landing.pricingText')}</p>
          </div>
          <Link to="/pricing" className="btn-primary btn-lg shrink-0">{t('landing.pricingCta')}<ArrowRight size={18} /></Link>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="bg-slate-50 border-t border-slate-200 scroll-mt-16">
        <div className="container-page py-20 grid lg:grid-cols-3 gap-10">
          <h2 className="text-3xl font-extrabold text-slate-900">{t('landing.faqTitle')}</h2>
          <div className="lg:col-span-2">
            {[1, 2, 3, 4, 5, 6].map((n) => <FaqItem key={n} q={t(`landing.q${n}`)} a={t(`landing.a${n}`)} />)}
          </div>
        </div>
      </section>

      {/* Final call to action */}
      <section className="container-page py-20">
        <div className="rounded-3xl bg-brand-gradient p-10 sm:p-14 text-center text-white shadow-lift">
          <h2 className="text-3xl sm:text-4xl font-extrabold">{t('landing.ctaTitle')}</h2>
          <p className="mt-3 text-brand-100">{t('landing.ctaText')}</p>
          <Link to="/register" className="mt-8 inline-flex btn btn-lg bg-white text-brand-700 hover:bg-brand-50">
            {t('landing.ctaPrimary')}<ArrowRight size={18} />
          </Link>
        </div>
      </section>
    </PublicLayout>
  );
}
