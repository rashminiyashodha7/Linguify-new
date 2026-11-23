import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { LayoutDashboard, Mic, CreditCard, Users, Search, ShieldCheck, LogOut, Menu, X } from 'lucide-react';
import { Logo, LanguageSwitcher } from './Brand';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../i18n';
import { roleKind, homeFor } from '../utils/roles';

const NAV = {
  learner: [
    { to: '/dashboard', key: 'nav.dashboard', icon: LayoutDashboard },
    { to: '/speaking-room', key: 'nav.practice', icon: Mic },
    { to: '/pricing', key: 'nav.plans', icon: CreditCard },
  ],
  teacher: [
    { to: '/portal', key: 'nav.classes', icon: Users },
    { to: '/pricing', key: 'nav.plans', icon: CreditCard },
  ],
  recruiter: [
    { to: '/portal', key: 'nav.talent', icon: Search },
    { to: '/pricing', key: 'nav.plans', icon: CreditCard },
  ],
  admin: [
    { to: '/admin', key: 'nav.admin', icon: ShieldCheck },
  ],
};

const ROLE_BADGE = { learner: 'badge-brand', teacher: 'badge-green', recruiter: 'badge-amber', admin: 'badge-red' };

function initials(user) {
  const source = user?.full_name || user?.email || '?';
  return source.split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((s) => s[0].toUpperCase()).join('');
}

// Signed-in layout: one consistent header for learners, teachers, recruiters and administrators
export default function AppShell({ children, wide = false }) {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const kind = roleKind(user?.role);
  const items = NAV[kind];

  const linkClass = ({ isActive }) =>
    `flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition ${
      isActive ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'}`;

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className={`mx-auto w-full px-4 sm:px-6 lg:px-8 flex h-16 items-center gap-6 ${wide ? 'max-w-[90rem]' : 'max-w-7xl'}`}>
          <Logo to={homeFor(user?.role)} />
          <nav className="hidden md:flex items-center gap-1" aria-label="Main">
            {items.map(({ to, key, icon: Icon }) => (
              <NavLink key={to + key} to={to} className={linkClass}><Icon size={17} />{t(key)}</NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <LanguageSwitcher compact />
            <div className="hidden sm:flex items-center gap-3 pl-3 ml-1 border-l border-slate-200">
              <div className="h-9 w-9 rounded-full bg-brand-gradient text-white grid place-items-center text-sm font-bold">
                {initials(user)}
              </div>
              <div className="leading-tight max-w-[12rem]">
                <div className="text-sm font-semibold text-slate-900 truncate">{user?.full_name || user?.email}</div>
                <span className={`${ROLE_BADGE[kind]} !px-2 !py-0 text-[10px]`}>{user?.role}</span>
              </div>
            </div>
            <button onClick={logout} className="btn-ghost hidden sm:inline-flex !px-3" title={t('common.logout')}>
              <LogOut size={17} /><span className="hidden lg:inline">{t('common.logout')}</span>
            </button>
            <button className="btn-ghost md:hidden !px-2.5" onClick={() => setOpen((o) => !o)} aria-label={t('common.menu')}>
              {open ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
        {open && (
          <div className="md:hidden border-t border-slate-200 bg-white">
            <nav className="container-page py-3 flex flex-col gap-1">
              {items.map(({ to, key, icon: Icon }) => (
                <NavLink key={to + key} to={to} className={linkClass} onClick={() => setOpen(false)}>
                  <Icon size={17} />{t(key)}
                </NavLink>
              ))}
              <div className="mt-2 pt-3 border-t border-slate-100 flex items-center justify-between">
                <span className="text-sm text-slate-500 truncate">{user?.email}</span>
                <button onClick={logout} className="btn-secondary btn-sm"><LogOut size={15} />{t('common.logout')}</button>
              </div>
            </nav>
          </div>
        )}
      </header>

      <main className={`flex-1 w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 ${wide ? 'max-w-[90rem]' : 'max-w-7xl'}`}>
        {children}
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className={`mx-auto w-full px-4 sm:px-6 lg:px-8 py-5 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-500 ${wide ? 'max-w-[90rem]' : 'max-w-7xl'}`}>
          <span>© {new Date().getFullYear()} Linguify · {t('common.estimateNote')}</span>
          <span className="flex gap-4">
            <Link to="/privacy" className="hover:text-slate-700">{t('landing.privacy')}</Link>
            <Link to="/terms" className="hover:text-slate-700">{t('landing.terms')}</Link>
          </span>
        </div>
      </footer>
    </div>
  );
}

// Page heading used across the signed-in pages
export function PageHeader({ title, subtitle, actions, eyebrow }) {
  return (
    <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 mb-8">
      <div>
        {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
        <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1.5 text-slate-500 max-w-2xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
