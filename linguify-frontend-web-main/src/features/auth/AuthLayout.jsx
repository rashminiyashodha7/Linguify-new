import React from 'react';
import { CheckCircle2 } from 'lucide-react';
import { Logo, LanguageSwitcher } from '../../components/Brand';
import { useI18n } from '../../i18n';

// Split screen for sign-in and registration: brand story on the left, the form on the right
export default function AuthLayout({ children }) {
  const { t } = useI18n();
  return (
    <div className="min-h-screen grid lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] bg-white">
      <aside className="relative hidden lg:flex flex-col justify-between overflow-hidden bg-gradient-to-br from-brand-950 via-brand-800 to-accent-600 p-12 text-white">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-white/10 blur-3xl" aria-hidden="true" />
        <div className="absolute -bottom-32 -left-16 h-96 w-96 rounded-full bg-accent-400/30 blur-3xl" aria-hidden="true" />
        <Logo light />
        <div className="relative max-w-md">
          <h2 className="text-4xl font-extrabold leading-tight">{t('auth.panelTitle')}</h2>
          <p className="mt-4 text-brand-100 leading-relaxed">{t('auth.panelText')}</p>
          <ul className="mt-8 space-y-3">
            {['auth.panel1', 'auth.panel2', 'auth.panel3'].map((k) => (
              <li key={k} className="flex items-center gap-3"><CheckCircle2 size={20} className="text-emerald-300" />{t(k)}</li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-brand-200">{t('common.estimateNote')}</p>
      </aside>
      <section className="flex flex-col">
        <div className="flex items-center justify-between p-5 sm:p-6">
          <div className="lg:hidden"><Logo /></div>
          <div className="ml-auto"><LanguageSwitcher /></div>
        </div>
        <div className="flex-1 flex items-center justify-center px-5 pb-12">
          <div className="w-full max-w-md">{children}</div>
        </div>
      </section>
    </div>
  );
}
