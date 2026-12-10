import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import {
  Home, Mic, CreditCard, LogOut, Menu, X, Settings, ChevronDown, UserRound, ChevronRight,
  Sun, MessageSquareHeart, Compass, GraduationCap, Globe, LineChart, Briefcase, UserSquare2, MessageSquare,
  ClipboardCheck, School, Users, Globe2, Send, Building2, LayoutDashboard, BookOpen, ShieldCheck, History, Server,
} from 'lucide-react';
import { Logo, LogoMark, LanguageSwitcher } from './Brand';
import Avatar from './Avatar';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../i18n';
import { roleKind, homeFor } from '../utils/roles';
import { useTheme } from '../context/ThemeContext';
import NotificationBell from './engage/NotificationBell';
import { fetchUnread } from '../api/portal';
import WelcomeGuide, { restartGuide } from './engage/WelcomeGuide';
import { FeedbackHost } from './engage/Feedback';
import ThemeToggle from './engage/ThemeToggle';
export { ThemeToggle };

/** The account's saved theme is applied once per sign-in on this device (so it follows the user between devices);
 *  after that, the choice made on this device is kept and saved back to the account. */
function ThemeSync() {
  const { user } = useAuth();
  const { theme, setTheme } = useTheme();
  useEffect(() => {
    if (!user?.id) return;
    const key = 'linguify.themeSynced';
    let synced = null;
    try { synced = sessionStorage.getItem(key); } catch { /* ignore */ }
    if (synced === user.id) return;
    try { sessionStorage.setItem(key, user.id); } catch { /* ignore */ }
    const saved = user.ui_prefs?.theme;
    if (saved && saved !== theme) setTheme(saved);
  }, [user?.id]);
  return null;
}

// The navigation pane: every main feature of the role, grouped, so any page is one click away. Items may point
// at a tab (?tab=) or a section of a page (#id); the item for the current place is highlighted.
const LEARNER_NAV = (adult) => [
  { group: 'nav.gLearn', items: [
    { to: '/dashboard', key: 'nav.home', icon: Home },
    { to: '/speaking-room', key: 'nav.practice', icon: Mic },
    { to: '/dashboard#progress', key: 'nav.progress', icon: LineChart },
  ] },
  ...(adult ? [{ group: 'nav.gCareer', items: [
    { to: '/dashboard#career', key: 'nav.career', icon: Briefcase },
    { to: '/settings/career', key: 'site.careerTab', icon: UserSquare2 },
  ] }] : []),
  { group: 'nav.gClasses', items: [
    { to: '/classes', key: 'nav.myClasses', icon: GraduationCap },
    { to: '/classes?tab=messages', key: 'nav.messages', icon: MessageSquare, badge: 'messages' },
    { to: '/classes?tab=reviews', key: 'nav.reviews', icon: ClipboardCheck },
  ] },
  { group: 'nav.gAccount', items: [
    { to: '/pricing', key: 'nav.plans', icon: CreditCard },
    { to: '/settings', key: 'set.title', icon: Settings, prefix: true },
  ] },
];
const NAV = {
  teacher: () => [
    { group: 'nav.gTeaching', items: [
      { to: '/portal', key: 'nav.home', icon: Home },
      { to: '/portal?tab=reviews', key: 'nav.reviews', icon: ClipboardCheck, badge: 'reviews' },
      { to: '/portal?tab=messages', key: 'nav.messages', icon: MessageSquare, badge: 'messages' },
    ] },
    { group: 'nav.gAccount', items: [
      { to: '/settings/institution', key: 'inst.title', icon: School },
      { to: '/pricing', key: 'nav.plans', icon: CreditCard },
      { to: '/settings', key: 'set.title', icon: Settings, prefix: true },
    ] },
  ],
  recruiter: () => [
    { group: 'nav.gTalent', items: [
      { to: '/portal', key: 'nav.home', icon: Home },
      { to: '/portal?tab=applicants', key: 'nav.applicants', icon: Users },
      { to: '/portal?tab=pool', key: 'nav.pool', icon: Globe2 },
      { to: '/portal?tab=screenings', key: 'nav.screenings', icon: Send },
    ] },
    { group: 'nav.gAccount', items: [
      { to: '/portal?tab=organisation', key: 'nav.organization', icon: Building2 },
      { to: '/pricing', key: 'nav.plans', icon: CreditCard },
      { to: '/settings', key: 'set.title', icon: Settings, prefix: true },
    ] },
  ],
  admin: () => [
    { group: 'nav.gAdmin', items: [
      { to: '/admin', key: 'admin.tabOverview', icon: LayoutDashboard },
      { to: '/admin?tab=users', key: 'admin.tabUsers', icon: Users, badge: 'users' },
      { to: '/admin?tab=classes', key: 'admin.tabClasses', icon: School, badge: 'classes' },
      { to: '/admin?tab=payments', key: 'admin.tabPayments', icon: CreditCard },
      { to: '/admin?tab=feedback', key: 'ux.fbTab', icon: MessageSquareHeart, badge: 'feedback' },
    ] },
    { group: 'nav.gSystem', items: [
      { to: '/admin?tab=questions', key: 'admin.tabQuestions', icon: BookOpen },
      { to: '/admin?tab=quality', key: 'admin.tabQuality', icon: ShieldCheck },
      { to: '/admin?tab=activity', key: 'admin.tabActivity', icon: History },
      { to: '/admin?tab=system', key: 'admin.tabSystem', icon: Server },
      { to: '/settings', key: 'set.title', icon: Settings, prefix: true },
    ] },
  ],
};
// the tab a page shows when the address has none
const DEFAULT_TAB = { '/classes': 'classes', '/portal': '', '/admin': 'overview' };
const ROLE_BADGE = { learner: 'badge-brand', teacher: 'badge-green', recruiter: 'badge-amber', admin: 'badge-red' };

function navFor(user) {
  const kind = roleKind(user?.role);
  if (kind === 'learner') return LEARNER_NAV(['University Student', 'Working Professional'].includes(user?.role));
  return NAV[kind]();
}

function parts(to) {
  const u = new URL(to, 'http://x');
  return { path: u.pathname, tab: u.searchParams.get('tab') || '', hash: u.hash || '' };
}

/** The item for the current place: an exact match of page, tab and section first, else a section prefix. */
function activeItem(groups, location) {
  const params = new URLSearchParams(location.search);
  const here = { path: location.pathname, tab: params.get('tab') || '', hash: location.hash || '' };
  const norm = (p, tab) => (tab || DEFAULT_TAB[p] || '');
  const items = groups.flatMap((g) => g.items);
  const exact = items.find((it) => {
    const p = parts(it.to);
    return p.path === here.path && norm(p.path, p.tab) === norm(here.path, here.tab) && p.hash === here.hash;
  }) || items.find((it) => {
    const p = parts(it.to);
    return p.path === here.path && norm(p.path, p.tab) === norm(here.path, here.tab) && !p.hash;
  });
  return exact || items.find((it) => it.prefix && here.path.startsWith(parts(it.to).path)) || null;
}

/** Badges: unread messages and (teachers) reviews waiting, checked every 30 seconds and when a notice arrives;
 *  the admin console reports its own counts. */
function useBadges() {
  const { user } = useAuth();
  const [b, setB] = useState({});
  const kind = roleKind(user?.role);
  useEffect(() => {
    const onAdmin = (e) => setB((x) => ({ ...x, ...(e.detail || {}) }));
    window.addEventListener('linguify:admin-badges', onAdmin);
    if (kind !== 'learner' && kind !== 'teacher') return () => window.removeEventListener('linguify:admin-badges', onAdmin);
    let alive = true;
    const load = () => document.visibilityState !== 'hidden' && fetchUnread()
      .then((r) => alive && setB((x) => ({ ...x, messages: r.data.messages || 0, reviews: r.data.reviews_waiting || 0 }))).catch(() => {});
    load();
    const id = setInterval(load, 30000);
    window.addEventListener('linguify:new-notices', load);
    window.addEventListener('linguify:messages-read', load);
    window.addEventListener('focus', load);
    return () => {
      alive = false; clearInterval(id);
      window.removeEventListener('linguify:admin-badges', onAdmin);
      window.removeEventListener('linguify:new-notices', load);
      window.removeEventListener('linguify:messages-read', load);
      window.removeEventListener('focus', load);
    };
  }, [kind]);
  return b;
}

function NavItems({ groups, compact, onNavigate }) {
  const { t } = useI18n();
  const location = useLocation();
  const badges = useBadges();
  const current = activeItem(groups, location);
  return (
    <div className="space-y-5">
      {groups.map((g) => (
        <div key={g.group}>
          <div className={`mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-[.12em] text-slate-400 ${compact ? 'hidden xl:block' : ''}`}>{t(g.group)}</div>
          <ul className="space-y-0.5">
            {g.items.map((it) => {
              const { to, key, icon: Icon, badge } = it;
              const isActive = current === it;
              const n = badge ? badges[badge] || 0 : 0;
              return (
                <li key={to + key}>
                  <Link to={to} title={t(key)} aria-current={isActive ? 'page' : undefined}
                    onClick={() => {
                      onNavigate?.();
                      const p = parts(to);
                      // the same section again: scroll to it (the address does not change)
                      if (p.hash && p.path === location.pathname && p.hash === location.hash) {
                        document.getElementById(p.hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                      }
                    }}
                    className={`group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                      isActive ? 'bg-slate-100 text-slate-900 dark:bg-white/10 dark:text-white' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                    } ${compact ? 'xl:justify-start justify-center' : ''}`}>
                    <span className={`grid h-6 w-6 shrink-0 place-items-center ${isActive ? 'text-brand-600 dark:text-brand-300' : 'text-slate-400 group-hover:text-slate-600'}`}>
                      <Icon size={18} />
                    </span>
                    <span className={compact ? 'hidden xl:inline truncate' : 'truncate'}>{t(key)}</span>
                    {n > 0 && (
                      <span className={`ml-auto grid h-5 min-w-[1.25rem] place-items-center rounded-full bg-red-600 px-1 text-[11px] font-bold text-white ${compact ? 'absolute right-1 top-1 xl:static' : ''}`}
                        aria-label={String(n)}>{n > 9 ? '9+' : n}</span>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}

/** Scrolls to the section named in the address (#progress, #career, ...) once the page has drawn it. */
function useHashScroll() {
  const location = useLocation();
  const lastPath = useRef(location.pathname);
  useEffect(() => {
    const id = location.hash.replace('#', '');
    const newPage = lastPath.current !== location.pathname;
    lastPath.current = location.pathname;
    if (!id) { if (newPage) window.scrollTo({ top: 0 }); return undefined; }
    let tries = 0;
    const timer = setInterval(() => {
      const el = document.getElementById(id);
      tries += 1;
      if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'start' }); clearInterval(timer); }
      if (tries > 40) clearInterval(timer);
    }, 100);
    return () => clearInterval(timer);
  }, [location.pathname, location.hash]);
}

function UserMenu() {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const kind = roleKind(user?.role);
  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', close);
    document.addEventListener('keydown', esc);
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc); };
  }, []);
  return (
    <div className="relative" ref={ref}>
      <button type="button" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-2.5 rounded-full py-1 pl-1 pr-2 transition hover:bg-slate-100">
        <Avatar user={user} size={34} />
        <span className="hidden min-w-0 text-left leading-tight md:block">
          <span className="block max-w-[11rem] truncate text-sm font-semibold text-slate-900">{user?.full_name || user?.email}</span>
          <span className="block max-w-[11rem] truncate text-[11px] text-slate-500">{user?.username ? `@${user.username}` : user?.role}</span>
        </span>
        <ChevronDown size={15} className="hidden text-slate-400 md:block" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-50 mt-2 w-64 overflow-hidden rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl animate-fade-up">
          <div className="flex items-center gap-3 rounded-xl px-3 py-3">
            <Avatar user={user} size={40} />
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold text-slate-900">{user?.full_name || user?.email}</div>
              <div className="truncate text-xs text-slate-500">{user?.email}</div>
              <span className={`${ROLE_BADGE[kind]} mt-1 !px-2 !py-0 text-[10px]`}>{user?.role}</span>
            </div>
          </div>
          <div className="my-1 h-px bg-slate-100" />
          <Link role="menuitem" to="/settings" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><UserRound size={16} />{t('set.profile')}</Link>
          <Link role="menuitem" to="/settings/security" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><Settings size={16} />{t('set.title')}</Link>
          <Link role="menuitem" to="/settings/appearance" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><Sun size={16} />{t('ux.appearance')}</Link>
          <button role="menuitem" onClick={() => { setOpen(false); restartGuide(); }} className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><Compass size={16} />{t('ux.showGuide')}</button>
          <Link role="menuitem" to="/settings/appearance#feedback" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><MessageSquareHeart size={16} />{t('ux.giveFeedback')}</Link>
          <Link role="menuitem" to="/" onClick={() => setOpen(false)} className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"><Globe size={16} />{t('nav.website')}</Link>
          <div className="my-1 h-px bg-slate-100" />
          <button role="menuitem" onClick={logout} className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm text-red-600 hover:bg-red-50"><LogOut size={16} />{t('common.logout')}</button>
        </div>
      )}
    </div>
  );
}

// Signed-in layout for learners, teachers, recruiters and administrators: a sidebar (icons only on mid-size
// screens), a top bar with the language and the account menu, and a drawer on phones
export default function AppShell({ children, wide = false }) {
  const { user, logout } = useAuth();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const kind = roleKind(user?.role);
  const groups = navFor(user);
  useHashScroll();

  useEffect(() => { setOpen(false); }, [location.pathname, location.search, location.hash]);
  useEffect(() => {
    document.body.style.overflow = open ? 'hidden' : '';
    return () => { document.body.style.overflow = ''; };
  }, [open]);

  return (
    <div className="min-h-screen bg-surface">
      <ThemeSync />
      <WelcomeGuide />
      <FeedbackHost />
      {/* sidebar (laptop and wider) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[76px] flex-col border-r border-slate-200/80 bg-white/90 backdrop-blur lg:flex xl:w-64">
        <div className="flex h-16 items-center justify-center px-4 xl:justify-start xl:px-5">
          <span className="xl:hidden"><Link to={homeFor(user?.role)} aria-label="Linguify home"><LogoMark /></Link></span>
          <span className="hidden xl:block"><Logo to={homeFor(user?.role)} /></span>
        </div>
        <nav className="flex-1 overflow-y-auto px-3 py-4" aria-label="Main">
          <NavItems groups={groups} compact />
        </nav>
        <div className="border-t border-slate-100 p-3">
          <button onClick={logout} title={t('common.logout')}
            className="flex w-full items-center justify-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-500 transition hover:bg-red-50 hover:text-red-600 xl:justify-start">
            <LogOut size={18} /><span className="hidden xl:inline">{t('common.logout')}</span>
          </button>
        </div>
      </aside>

      {/* drawer (phones and tablets) */}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
          <div className="absolute inset-0 bg-slate-900/40 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="absolute left-0 top-0 flex h-[100dvh] w-[82%] max-w-xs flex-col bg-white shadow-2xl animate-fade-up">
            <div className="flex h-16 items-center justify-between px-4">
              <Logo to={homeFor(user?.role)} />
              <button className="btn-ghost !p-2" onClick={() => setOpen(false)} aria-label={t('common.close')}><X size={20} /></button>
            </div>
            <div className="mx-4 mb-3 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
              <Avatar user={user} size={40} />
              <div className="min-w-0"><div className="truncate text-sm font-semibold">{user?.full_name || user?.email}</div>
                <span className={`${ROLE_BADGE[kind]} !px-2 !py-0 text-[10px]`}>{user?.role}</span></div>
            </div>
            <nav className="flex-1 overflow-y-auto px-3 pb-4" aria-label="Main"><NavItems groups={groups} onNavigate={() => setOpen(false)} /></nav>
            <div className="border-t border-slate-100 p-4">
              <button onClick={logout} className="btn-secondary w-full"><LogOut size={16} />{t('common.logout')}</button>
            </div>
          </div>
        </div>
      )}

      <div className="flex min-h-screen flex-col lg:pl-[76px] xl:pl-64">
        <header className="sticky top-0 z-20 border-b border-slate-200/70 bg-white/80 backdrop-blur-xl">
          <div className="flex h-16 items-center gap-2 px-3 sm:gap-3 sm:px-6 lg:px-8">
            <button className="btn-ghost -ml-1 shrink-0 !p-2 lg:hidden" onClick={() => setOpen(true)} aria-label={t('common.menu')} aria-expanded={open}><Menu size={21} /></button>
            <span className="lg:hidden"><Logo to={homeFor(user?.role)} markOnlyOnPhone /></span>
            <div className="ml-auto flex items-center gap-0.5 sm:gap-2 [&>*]:shrink-0">
              <LanguageSwitcher compact />
              <ThemeToggle />
              <NotificationBell />
              <UserMenu />
            </div>
          </div>
        </header>

        <main className={`mx-auto w-full flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-8 ${wide ? 'max-w-[110rem]' : 'max-w-[90rem]'}`}>
          <div className="animate-fade-up">{children}</div>
        </main>

        <footer className="border-t border-slate-200/70 bg-white/60">
          <div className={`mx-auto flex w-full flex-col items-center justify-between gap-2 px-4 py-5 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8 ${wide ? 'max-w-[110rem]' : 'max-w-[90rem]'}`}>
            <span className="text-center sm:text-left">© {new Date().getFullYear()} Linguify · {t('common.estimateNote')}</span>
            <span className="flex flex-wrap justify-center gap-4">
              <Link to="/about" className="hover:text-slate-700">{t('nav.about')}</Link>
              <Link to="/contact" className="hover:text-slate-700">{t('nav.contact')}</Link>
              <Link to="/privacy" className="hover:text-slate-700">{t('landing.privacy')}</Link>
              <Link to="/terms" className="hover:text-slate-700">{t('landing.terms')}</Link>
            </span>
          </div>
        </footer>
      </div>
    </div>
  );
}

/** Breadcrumb trail for the signed-in pages: Home, then the given steps ({to, label}); the last step is the
 *  current page. Shown on every page except the role's home itself. */
export function Breadcrumbs({ items = [] }) {
  const { user } = useAuth();
  const { t } = useI18n();
  const home = homeFor(user?.role);
  return (
    <nav aria-label={t('nav.breadcrumb')} className="mb-3">
      <ol className="flex flex-wrap items-center gap-1 text-sm text-slate-500">
        <li><Link to={home} className="inline-flex items-center gap-1 rounded px-1 font-medium hover:text-slate-900 hover:underline"><Home size={14} />{t('nav.home')}</Link></li>
        {items.map((c, i) => (
          <li key={i} className="flex items-center gap-1">
            <ChevronRight size={14} className="text-slate-300" aria-hidden="true" />
            {c.to && i < items.length - 1
              ? <Link to={c.to} className="rounded px-1 hover:text-slate-900 hover:underline">{c.label}</Link>
              : <span className="px-1 text-slate-700" aria-current="page">{c.label}</span>}
          </li>
        ))}
      </ol>
    </nav>
  );
}

// Page heading used across the signed-in pages: breadcrumbs back to Home, the title, a short text and the page's
// actions, on the page background (no banner). `image` and `plain` are accepted for older callers.
// eslint-disable-next-line no-unused-vars
export function PageHeader({ title, subtitle, actions, eyebrow, plain, image, crumbs }) {
  const { user } = useAuth();
  const location = useLocation();
  const atHome = location.pathname === homeFor(user?.role);
  return (
    <div className="mb-6 border-b border-slate-200 pb-5 dark:border-[#24304b]">
      {!atHome && <Breadcrumbs items={crumbs || [{ label: title }]} />}
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div className="min-w-0">
          {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-[1.75rem]">{title}</h1>
          {subtitle && <p className="mt-1 max-w-3xl text-[15px] text-slate-500">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  );
}
