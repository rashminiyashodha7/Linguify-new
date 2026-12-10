import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, CheckCircle2, Mic, Target, BarChart3, Sparkles, ShieldCheck, UserCheck, Map, Languages,
  GraduationCap, School, Briefcase, FlaskConical, ChevronDown, Lock, Smartphone, Award,
} from 'lucide-react';
import PublicLayout from '../../components/PublicLayout';
import { Waveform } from '../../components/Illustrations';
import Photo from '../../components/Photo';
import { IMAGES } from '../../assets/images';
import { useI18n } from '../../i18n';
import { useAuth } from '../../context/AuthContext';
import { roleKind, homeFor } from '../../utils/roles';

// A sample result card, so visitors see what they will get
function ResultPreview() {
  const { t } = useI18n();
  const bars = [['landing.mockFluency', 72, '6.5'], ['landing.mockVocab', 78, '7.0'], ['landing.mockGrammar', 67, '6.0']];
  return (
    <div className="relative">
      <div className="absolute -inset-6 bg-brand-gradient opacity-20 blur-3xl rounded-[3rem]" aria-hidden="true" />
      <div className="relative glass rounded-3xl p-6 sm:p-7 shadow-lift">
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
    <div className="mb-3 rounded-2xl bg-white px-5 shadow-sm ring-1 ring-slate-200/70">
      <button className="flex w-full items-center justify-between gap-4 py-5 text-left" onClick={() => setOpen((o) => !o)}
        aria-expanded={open}>
        <span className="font-semibold text-slate-900">{q}</span>
        <ChevronDown size={18} className={`shrink-0 text-slate-400 transition ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && <p className="pb-5 -mt-1 text-slate-600 leading-relaxed animate-fade-up">{a}</p>}
    </div>
  );
}

export default function Landing() {
  const { t } = useI18n();
  const { user, token } = useAuth();
  // Signed in: a learner goes straight to the speaking test; teachers, recruiters and admins are never offered
  // the test (it is for learners only) and go to their own dashboard instead. Visitors are sent to sign-up.
  const signedIn = Boolean(token && user);
  const isLearner = signedIn && roleKind(user.role) === 'learner';
  const cta = !signedIn ? { to: '/register', label: t('landing.ctaPrimary') }
    : isLearner ? { to: '/speaking-room', label: t('dash.start') }
    : { to: homeFor(user.role), label: t('nav.goToApp') };

  const features = [
    [Sparkles, 'landing.f1'], [BarChart3, 'landing.f2'], [UserCheck, 'landing.f3'],
    [Map, 'landing.f4'], [Languages, 'landing.f5'], [ShieldCheck, 'landing.f6'],
  ];
  const audiences = [
    [GraduationCap, 'landing.aLearners', signedIn ? homeFor(user.role) : '/register', 'from-brand-500 to-accent-500', IMAGES.audienceLearners],
    [School, 'landing.aTeachers', signedIn ? homeFor(user.role) : '/register', 'from-emerald-500 to-teal-500', IMAGES.audienceTeachers],
    [Briefcase, 'landing.aRecruiters', signedIn ? homeFor(user.role) : '/register', 'from-amber-500 to-orange-500', IMAGES.audienceRecruiters],
  ];

  return (
    <PublicLayout>
      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 -z-10 bg-aurora" aria-hidden="true" />
        <div className="absolute inset-0 -z-10 bg-dots opacity-50 [mask-image:linear-gradient(to_bottom,black,transparent_85%)]" aria-hidden="true" />
        <div className="container-page grid lg:grid-cols-2 gap-14 items-center py-16 sm:py-24">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full bg-white/80 py-1 pl-1 pr-3 text-xs font-semibold text-brand-700 shadow-sm ring-1 ring-brand-200">
              <span className="grid h-6 w-6 place-items-center rounded-full bg-brand-gradient text-white"><Mic size={12} /></span>{t('landing.badge')}
            </span>
            <h1 className="hero-title mt-6 text-4xl sm:text-5xl xl:text-6xl font-extrabold tracking-tight text-slate-900 leading-[1.08]">
              {t('landing.heroTitle')}{' '}
              <span className="text-gradient">{t('landing.heroAccent')}</span>
            </h1>
            <p className="mt-6 text-lg text-slate-600 leading-relaxed max-w-xl">{t('landing.heroText')}</p>
            <div className="mt-8 flex flex-col sm:flex-row gap-3">
              <Link to={cta.to} className="btn-primary btn-lg">{cta.label}<ArrowRight size={18} /></Link>
              {!signedIn && <a href="#teams" className="btn-secondary btn-lg">{t('landing.ctaSecondary')}</a>}
            </div>
            <ul className="mt-8 grid sm:grid-cols-3 gap-3 text-sm text-slate-600">
              {[[Award, 'landing.trust1'], [Lock, 'landing.trust2'], [Smartphone, 'landing.trust3']].map(([Icon, k]) => (
                <li key={k} className="flex items-start gap-2.5 rounded-xl bg-white/70 p-2.5 ring-1 ring-slate-200/70"><Icon size={16} className="mt-0.5 shrink-0 text-brand-600" />{t(k)}</li>
              ))}
            </ul>
          </div>
          <div className="relative mx-auto w-full max-w-xl lg:max-w-none">
            <div className="absolute -inset-6 rounded-[3rem] bg-brand-gradient opacity-20 blur-3xl" aria-hidden="true" />
            {/* real learner photo, with the sample result card overlapping it */}
            <div className="relative ml-auto w-full sm:w-[86%]">
              <Photo img={IMAGES.heroLearner} eager rounded="rounded-[2rem]" className="aspect-[5/4] w-full shadow-lift ring-1 ring-black/5 sm:aspect-square xl:aspect-[20/19]" />
              <div className="pointer-events-none absolute inset-0 rounded-[2rem] bg-photo-fade opacity-50" aria-hidden="true" />
              <div className="absolute left-4 top-4 flex items-center gap-3 rounded-2xl bg-white/90 px-3.5 py-2.5 shadow-card ring-1 ring-black/5 backdrop-blur sm:-left-8 sm:top-8 dark:bg-[#111a2e]/90 dark:ring-white/10">
                <span className="relative grid h-9 w-9 place-items-center rounded-xl bg-brand-gradient text-white">
                  <Mic size={16} /><span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-red-500 ring-2 ring-white" />
                </span>
                <div>
                  <div className="text-xs font-semibold text-slate-900">{t('ux.ph.live')}</div>
                  <Waveform bars={16} className="mt-1 h-4" color="bg-brand-500" />
                </div>
              </div>
              <span className="absolute right-4 top-4 hidden rounded-full bg-black/45 sm:inline-block px-3 py-1 text-xs font-medium text-white backdrop-blur">English · සිංහල · தமிழ்</span>
            </div>
            <div className="relative -mt-16 px-3 sm:-mt-28 sm:w-[68%] sm:px-0 lg:-ml-8"><ResultPreview /></div>
          </div>
        </div>
      </section>

      {/* Evidence from the needs survey */}
      <section className="relative overflow-hidden bg-ink-950 text-white">
        <Photo img={IMAGES.surveyHall} decorative className="absolute inset-0" />
        <div className="absolute inset-0 bg-ink-950/85" aria-hidden="true" />
        <div className="absolute left-1/2 top-0 -translate-x-1/2 opacity-30"><Waveform bars={60} className="h-24" color="bg-brand-400" /></div>
        <div className="container-page relative py-16">
          <h2 className="text-2xl sm:text-3xl font-bold text-center">{t('landing.statsTitle')}</h2>
          <div className="mt-10 grid sm:grid-cols-3 gap-6">
            {[['89%', 'landing.stat1'], ['100%', 'landing.stat2'], ['63%', 'landing.stat3']].map(([n, k]) => (
              <div key={k} className="rounded-2xl bg-white/[.06] p-6 text-center ring-1 ring-white/10 backdrop-blur transition hover:bg-white/10">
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
          {[[Target, 'landing.step1', IMAGES.stepGoal], [Mic, 'landing.step2', IMAGES.stepSpeak], [BarChart3, 'landing.step3', IMAGES.stepReport]].map(([Icon, k, img], i) => (
            <li key={k} className="card card-hover relative overflow-hidden">
              <div className="relative">
                <Photo img={img} className="aspect-[16/10] w-full" />
                <div className="pointer-events-none absolute inset-0 bg-photo-fade opacity-60" aria-hidden="true" />
                <span className="absolute left-5 top-5 rounded-full bg-white/90 px-3 py-1 text-xs font-bold text-brand-700 shadow-sm backdrop-blur dark:bg-[#111a2e]/90">{t('ux.gStep', { n: i + 1, total: 3 })}</span>
              </div>
              <div className="relative px-6 pb-6">
                <span className="-mt-7 grid h-14 w-14 place-items-center rounded-2xl bg-brand-gradient text-white shadow-lift ring-4 ring-white dark:ring-[#111a2e]"><Icon size={24} /></span>
                <h3 className="mt-4 text-lg font-bold text-slate-900">{t(k)}</h3>
                <p className="mt-2 text-slate-600 leading-relaxed">{t(`${k}Text`)}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      {/* Features */}
      <section id="features" className="relative scroll-mt-16 border-y border-slate-200/70 bg-surface">
        <div className="container-page py-20">
          <div className="max-w-2xl">
            <div className="eyebrow">{t('nav.features')}</div>
            <h2 className="mt-2 text-3xl sm:text-4xl font-extrabold text-slate-900">{t('landing.featuresTitle')}</h2>
            <p className="mt-3 text-slate-600">{t('landing.featuresText')}</p>
          </div>
          <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {features.map(([Icon, k]) => (
              <div key={k} className="card card-pad card-hover group">
                <div className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-gradient text-white shadow-[0_10px_22px_-10px_rgba(79,70,229,.8)] transition group-hover:scale-105"><Icon size={22} /></div>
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
          {audiences.map(([Icon, k, to, grad, img]) => (
            <div key={k} className="card card-hover group overflow-hidden flex flex-col">
              <div className="relative h-52 overflow-hidden">
                <Photo img={img} className="absolute inset-0 transition-transform duration-500 group-hover:scale-[1.03]" />
                <div className="pointer-events-none absolute inset-0 bg-photo-fade" aria-hidden="true" />
                <div className={`absolute inset-x-0 bottom-0 h-1.5 bg-gradient-to-r ${grad}`} aria-hidden="true" />
                <span className={`absolute bottom-5 left-6 grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br ${grad} text-white shadow-lg ring-2 ring-white/70`}><Icon size={24} /></span>
              </div>
              <div className="p-6 flex-1 flex flex-col">
                <h3 className="text-xl font-bold text-slate-900">{t(k)}</h3>
                <p className="mt-2 text-slate-600 leading-relaxed flex-1">{t(`${k}Text`)}</p>
                {k === 'landing.aLearners' && <p className="mt-3 text-xs text-slate-500">{t('goal.scope')}</p>}
                <Link to={to} className="mt-6 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:text-brand-800">
                  {t('common.getStarted')}<ArrowRight size={16} />
                </Link>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Research */}
      <section className="relative overflow-hidden bg-brand-deep text-white">
        <Photo img={IMAGES.researchCampus} decorative className="absolute inset-0" />
        <div className="absolute inset-0 bg-photo-deep" aria-hidden="true" />
        <div className="container-page relative py-24 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <FlaskConical size={30} className="text-brand-200" />
            <h2 className="mt-4 text-3xl sm:text-4xl font-extrabold">{t('landing.researchTitle')}</h2>
            <p className="mt-4 text-brand-100 leading-relaxed">{t('landing.researchText')}</p>
          </div>
          <ul className="grid gap-3">
            {['landing.r1', 'landing.r2', 'landing.r3', 'landing.r4'].map((k) => (
              <li key={k} className="flex items-start gap-3 rounded-2xl bg-white/10 p-4 ring-1 ring-white/15 backdrop-blur transition hover:bg-white/15">
                <CheckCircle2 size={20} className="mt-0.5 shrink-0 text-emerald-300" /><span>{t(k)}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* Pricing teaser */}
      <section className="container-page py-20">
        <div className="card relative overflow-hidden p-8 sm:p-12 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8">
          <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-brand-100 blur-3xl" aria-hidden="true" />
          <div className="relative max-w-2xl">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">{t('landing.pricingTitle')}</h2>
            <p className="mt-3 text-slate-600">{t('landing.pricingText')}</p>
          </div>
          <Link to="/pricing" className="btn-primary btn-lg relative shrink-0">{t('landing.pricingCta')}<ArrowRight size={18} /></Link>
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="bg-surface border-t border-slate-200/70 scroll-mt-16">
        <div className="container-page py-20 grid lg:grid-cols-3 gap-10">
          <h2 className="text-3xl font-extrabold text-slate-900">{t('landing.faqTitle')}</h2>
          <div className="lg:col-span-2">
            {[1, 2, 3, 4, 5, 6].map((n) => <FaqItem key={n} q={t(`landing.q${n}`)} a={t(`landing.a${n}`)} />)}
          </div>
        </div>
      </section>

      {/* Final call to action */}
      <section className="container-page py-20">
        <div className="relative overflow-hidden rounded-3xl bg-brand-deep p-10 sm:p-16 text-center text-white shadow-lift">
          <Photo img={IMAGES.ctaGraduate} decorative className="absolute inset-0" />
          <div className="absolute inset-0 bg-photo-deep" aria-hidden="true" />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 flex justify-center opacity-25" aria-hidden="true"><Waveform bars={48} className="h-20" /></div>
          <h2 className="relative text-3xl sm:text-4xl font-extrabold">{t('landing.ctaTitle')}</h2>
          <p className="relative mt-3 text-brand-100">{t('landing.ctaText')}</p>
          <Link to={cta.to} className="relative mt-8 inline-flex btn btn-lg bg-white text-brand-700 shadow-lg hover:bg-brand-50">
            {cta.label}<ArrowRight size={18} />
          </Link>
        </div>
      </section>
    </PublicLayout>
  );
}
