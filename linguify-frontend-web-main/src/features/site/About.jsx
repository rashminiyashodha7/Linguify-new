import React from 'react';
import { Link } from 'react-router-dom';
import { Mic, ClipboardCheck, GraduationCap, School, Briefcase, Lock, Languages, LineChart, ArrowRight } from 'lucide-react';
import PublicLayout from '../../components/PublicLayout';
import Photo from '../../components/Photo';
import { IMAGES } from '../../assets/images';
import { useI18n } from '../../i18n';

/** The public About page: what Linguify is, how the assessment works, who it serves and how data is handled. */
export default function About() {
  const { t } = useI18n();
  const steps = [
    [Mic, 'site.about.s1', 'site.about.s1t'],
    [ClipboardCheck, 'site.about.s2', 'site.about.s2t'],
    [LineChart, 'site.about.s3', 'site.about.s3t'],
  ];
  const audiences = [
    [GraduationCap, 'site.about.aLearners', 'site.about.aLearnersT'],
    [School, 'site.about.aTeachers', 'site.about.aTeachersT'],
    [Briefcase, 'site.about.aRecruiters', 'site.about.aRecruitersT'],
  ];
  const values = [
    [ClipboardCheck, 'site.about.v1', 'site.about.v1t'],
    [Lock, 'site.about.v2', 'site.about.v2t'],
    [Languages, 'site.about.v3', 'site.about.v3t'],
  ];
  return (
    <PublicLayout>
      <section className="border-b border-slate-200 bg-white">
        <div className="container-page grid items-center gap-10 py-14 lg:grid-cols-2 lg:py-20">
          <div>
            <p className="text-sm font-semibold uppercase tracking-wider text-brand-700">{t('nav.about')}</p>
            <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">{t('site.about.title')}</h1>
            <p className="mt-4 max-w-xl text-lg leading-relaxed text-slate-600">{t('site.about.lead')}</p>
            <div className="mt-6 flex flex-wrap gap-3">
              <Link to="/register" className="btn-primary">{t('common.getStarted')}<ArrowRight size={16} /></Link>
              <Link to="/contact" className="btn-secondary">{t('nav.contact')}</Link>
            </div>
          </div>
          <Photo img={IMAGES.researchCampus} rounded="rounded-xl" className="aspect-[4/3] w-full border border-slate-200" />
        </div>
      </section>

      <section className="bg-slate-50">
        <div className="container-page py-14">
          <h2 className="text-2xl font-semibold text-slate-900">{t('site.about.howTitle')}</h2>
          <p className="mt-2 max-w-3xl text-slate-600">{t('site.about.howLead')}</p>
          <ol className="mt-8 grid gap-4 md:grid-cols-3">
            {steps.map(([Icon, title, text], i) => (
              <li key={title} className="card p-6">
                <div className="flex items-center gap-3">
                  <span className="grid h-8 w-8 place-items-center rounded-md border border-slate-200 bg-white text-sm font-semibold text-slate-700">{i + 1}</span>
                  <Icon size={18} className="text-slate-500" />
                </div>
                <h3 className="mt-4 font-semibold text-slate-900">{t(title)}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{t(text)}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="bg-white">
        <div className="container-page py-14">
          <h2 className="text-2xl font-semibold text-slate-900">{t('site.about.whoTitle')}</h2>
          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {audiences.map(([Icon, title, text]) => (
              <div key={title} className="rounded-xl border border-slate-200 p-6">
                <Icon size={20} className="text-slate-500" />
                <h3 className="mt-3 font-semibold text-slate-900">{t(title)}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{t(text)}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-slate-200 bg-slate-50">
        <div className="container-page grid gap-10 py-14 lg:grid-cols-[1fr_2fr]">
          <div>
            <h2 className="text-2xl font-semibold text-slate-900">{t('site.about.valuesTitle')}</h2>
            <p className="mt-2 text-slate-600">{t('site.about.valuesLead')}</p>
          </div>
          <dl className="grid gap-6 sm:grid-cols-3">
            {values.map(([Icon, title, text]) => (
              <div key={title}>
                <dt className="flex items-center gap-2 font-semibold text-slate-900"><Icon size={17} className="text-slate-500" />{t(title)}</dt>
                <dd className="mt-1.5 text-sm leading-relaxed text-slate-600">{t(text)}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="bg-white">
        <div className="container-page flex flex-col items-start justify-between gap-4 py-12 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-xl font-semibold text-slate-900">{t('site.about.ctaTitle')}</h2>
            <p className="mt-1 text-slate-600">{t('site.about.ctaText')}</p>
          </div>
          <Link to="/contact" className="btn-primary">{t('nav.contact')}<ArrowRight size={16} /></Link>
        </div>
      </section>
    </PublicLayout>
  );
}
