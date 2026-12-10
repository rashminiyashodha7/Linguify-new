import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { Logo, LanguageSwitcher } from './Brand';
import ThemeToggle from './engage/ThemeToggle';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../i18n';
import { homeFor } from '../utils/roles';

const SECTIONS = [
  { href: '/#features', key: 'nav.features' },
  { href: '/#how', key: 'nav.how' },
  { href: '/#teams', key: 'nav.teams' },
  { href: '/pricing', key: 'nav.pricing', route: true },
  { href: '/#faq', key: 'nav.faq' },
  { href: '/about', key: 'nav.about', route: true },
  { href: '/contact', key: 'nav.contact', route: true },
];

export function PublicNav() {
  const { t } = useI18n();
  const { user, token } = useAuth();
  const [open, setOpen] = useState(false);
  const signedIn = Boolean(token && user);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/60 bg-white/75 backdrop-blur-xl">
      <div className="container-page flex h-16 items-center gap-3 sm:gap-6">
        <Logo />
        <nav className="hidden xl:flex items-center gap-1 whitespace-nowrap" aria-label="Main">
          {SECTIONS.map((s) => s.route
            ? <Link key={s.key} to={s.href} className="btn-ghost !px-3 whitespace-nowrap">{t(s.key)}</Link>
            : <a key={s.key} href={s.href} className="btn-ghost !px-3 whitespace-nowrap">{t(s.key)}</a>)}
        </nav>
        <div className="ml-auto flex items-center gap-1 sm:gap-2 [&>*]:shrink-0">
          <LanguageSwitcher />
          <ThemeToggle />
          {signedIn ? (
            <Link to={homeFor(user.role)} className="btn-primary hidden sm:inline-flex whitespace-nowrap">{t('nav.goToApp')}</Link>
          ) : (
            <>
              <Link to="/login" className="btn-ghost hidden sm:inline-flex whitespace-nowrap">{t('common.login')}</Link>
              <Link to="/register" className="btn-primary hidden sm:inline-flex whitespace-nowrap">{t('common.getStarted')}</Link>
            </>
          )}
          <button className="btn-ghost xl:hidden !px-2.5" onClick={() => setOpen((o) => !o)} aria-label={t('common.menu')} aria-expanded={open}>
            {open ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </div>
      {open && (
        <div className="xl:hidden max-h-[calc(100dvh-4rem)] overflow-y-auto border-t border-slate-200 bg-white">
          <nav className="container-page py-3 flex flex-col gap-1">
            {SECTIONS.map((s) => (s.route
              ? <Link key={s.key} to={s.href} onClick={() => setOpen(false)} className="btn-ghost justify-start">{t(s.key)}</Link>
              : <a key={s.key} href={s.href} onClick={() => setOpen(false)} className="btn-ghost justify-start">{t(s.key)}</a>))}
            <div className="grid grid-cols-2 gap-2 pt-2">
              {signedIn ? (
                <Link to={homeFor(user.role)} className="btn-primary col-span-2">{t('nav.goToApp')}</Link>
              ) : (
                <>
                  <Link to="/login" className="btn-secondary">{t('common.login')}</Link>
                  <Link to="/register" className="btn-primary">{t('common.getStarted')}</Link>
                </>
              )}
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}

export function PublicFooter() {
  const { t } = useI18n();
  return (
    <footer className="bg-ink-950 text-slate-400">
      <div className="container-page py-14 grid gap-10 md:grid-cols-5">
        <div className="md:col-span-2 space-y-4">
          <Logo light />
          <p className="max-w-sm text-sm leading-relaxed">{t('landing.footerTagline')}</p>
          <p className="text-xs">English · සිංහල · தமிழ்</p>
        </div>
        <div>
          <h3 className="text-sm font-semibold text-white mb-3">{t('landing.product')}</h3>
          <ul className="space-y-2 text-sm">
            <li><a href="/#features" className="hover:text-white">{t('nav.features')}</a></li>
            <li><a href="/#how" className="hover:text-white">{t('nav.how')}</a></li>
            <li><Link to="/pricing" className="hover:text-white">{t('nav.pricing')}</Link></li>
            <li><a href="/#faq" className="hover:text-white">{t('nav.faq')}</a></li>
          </ul>
        </div>
        <div>
          <h3 className="text-sm font-semibold text-white mb-3">{t('site.company')}</h3>
          <ul className="space-y-2 text-sm">
            <li><Link to="/about" className="hover:text-white">{t('nav.about')}</Link></li>
            <li><Link to="/contact" className="hover:text-white">{t('nav.contact')}</Link></li>
            <li><Link to="/verify" className="hover:text-white">{t('site.verifyCredential')}</Link></li>
          </ul>
        </div>
        <div>
          <h3 className="text-sm font-semibold text-white mb-3">{t('landing.legal')}</h3>
          <ul className="space-y-2 text-sm">
            <li><Link to="/privacy" className="hover:text-white">{t('landing.privacy')}</Link></li>
            <li><Link to="/terms" className="hover:text-white">{t('landing.terms')}</Link></li>
            <li><Link to="/credits" className="hover:text-white">{t('ux.cr.link')}</Link></li>
          </ul>
        </div>
      </div>
      <div className="border-t border-white/10">
        <div className="container-page py-5 text-xs flex flex-col sm:flex-row justify-between gap-2">
          <span>© {new Date().getFullYear()} Linguify. {t('landing.rights')}</span>
          <span>{t('common.estimateNote')}</span>
        </div>
      </div>
    </footer>
  );
}

export default function PublicLayout({ children }) {
  return (
    <div className="min-h-screen flex flex-col bg-white">
      <PublicNav />
      <main className="flex-1">{children}</main>
      <PublicFooter />
    </div>
  );
}
