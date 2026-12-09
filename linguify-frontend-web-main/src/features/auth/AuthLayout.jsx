import React from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Logo, LanguageSwitcher } from '../../components/Brand';
import ThemeToggle from '../../components/engage/ThemeToggle';
import Photo from '../../components/Photo';
import { IMAGES } from '../../assets/images';
import { useI18n } from '../../i18n';

// Split screen for sign-in and registration: a photo with the brand story on the left, the form on the right
export default function AuthLayout({ children, image = IMAGES.loginStudent }) {
  const { t } = useI18n();
  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-brand-deep p-10 text-white lg:flex xl:p-12">
        <Photo img={image} decorative eager className="absolute inset-0" />
        <div className="absolute inset-0 bg-gradient-to-b from-[#1e1b4b]/70 via-[#1e1b4b]/45 to-[#1e1b4b]/95" aria-hidden="true" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#1e1b4b]/80 via-[#1e1b4b]/35 to-accent-700/20" aria-hidden="true" />
        <div className="relative"><Logo light /></div>
        <div className="relative">
          <h2 className="text-3xl font-extrabold leading-tight xl:text-4xl">{t('auth.panelTitle')}</h2>
          <p className="mt-4 max-w-md leading-relaxed text-brand-100">{t('auth.panelText')}</p>
          <ul className="mt-7 space-y-3">
            {['auth.panel1', 'auth.panel2', 'auth.panel3'].map((k) => (
              <li key={k} className="flex items-center gap-3 text-sm"><span className="grid h-7 w-7 place-items-center rounded-full bg-white/10 ring-1 ring-white/20"><CheckCircle2 size={16} className="text-emerald-300" /></span>{t(k)}</li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-brand-200">{t('common.estimateNote')}</p>
      </aside>
      <section className="relative flex flex-col bg-aurora">
        <div className="flex items-center justify-between p-5 sm:p-6">
          <div className="lg:hidden"><Logo /></div>
          <div className="ml-auto flex items-center gap-1"><LanguageSwitcher /><ThemeToggle /></div>
        </div>
        <div className="flex flex-1 items-center justify-center px-4 pb-12 sm:px-6">
          <div className="w-full max-w-md rounded-3xl bg-white/80 p-6 shadow-card ring-1 ring-slate-200/70 backdrop-blur sm:p-8 animate-fade-up">{children}</div>
        </div>
      </section>
    </div>
  );
}
