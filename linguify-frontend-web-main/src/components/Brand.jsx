import React, { useEffect, useId, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Globe, Check, ChevronDown } from 'lucide-react';
import { LANGUAGES, useI18n } from '../i18n';

export function LogoMark({ className = 'h-9 w-9' }) {
  // each logo has its own gradient id: a hidden copy elsewhere on the page must not own the shared definition
  const id = `lg-mark-${useId().replace(/:/g, '')}`;
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4f46e5" />
          <stop offset="1" stopColor="#7c3aed" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#${id})`} />
      <path d="M16 20a6 6 0 0 1 6-6h20a6 6 0 0 1 6 6v14a6 6 0 0 1-6 6H30l-8 7v-7a6 6 0 0 1-6-6z" fill="#fff" opacity=".95" />
      <g stroke="#4f46e5" strokeWidth="3" strokeLinecap="round">
        <line x1="25" y1="24" x2="25" y2="30" /><line x1="30" y1="21" x2="30" y2="33" />
        <line x1="35" y1="23" x2="35" y2="31" /><line x1="40" y1="25.5" x2="40" y2="28.5" />
      </g>
    </svg>
  );
}

/** `markOnlyOnPhone`: only the mark below 400 px wide, so a full top bar (menu, language, theme, notifications,
 *  account) still fits on small phones without the name breaking over two lines. */
export function Logo({ to = '/', light = false, markOnlyOnPhone = false }) {
  return (
    <Link to={to} className="flex items-center gap-2.5 shrink-0 whitespace-nowrap" aria-label="Linguify home">
      <LogoMark />
      <span className={`text-xl font-bold tracking-tight ${markOnlyOnPhone ? 'hidden min-[400px]:inline' : ''} ${light ? 'text-white' : 'text-slate-900'}`}>
        Linguify
      </span>
    </Link>
  );
}

// Interface language menu: English, Sinhala, Tamil (the choice is remembered on this device)
export function LanguageSwitcher({ light = false, compact = false }) {
  const { lang, setLang, t, englishOnly } = useI18n();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  const current = LANGUAGES.find((l) => l.code === lang);

  useEffect(() => {
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  // during a speaking test the language cannot be changed
  if (englishOnly) {
    return (
      <span className={`flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold ${light ? 'text-white/80' : 'text-slate-500'}`}
        title={t('common.englishOnly')} lang="en">
        <Globe size={15} />{compact ? 'EN' : t('common.englishOnly')}
      </span>
    );
  }

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={t('common.language')}
        className={`flex shrink-0 items-center gap-1 whitespace-nowrap rounded-xl px-2 py-2 text-sm font-medium transition sm:gap-1.5 sm:px-3 ${
          light ? 'text-white/90 hover:bg-white/10' : 'text-slate-600 hover:bg-slate-100'}`}
      >
        <Globe size={16} className="shrink-0" />
        {/* the short name on phones, so the button never breaks over two lines */}
        {compact ? <span>{current.short}</span> : (
          <><span className="sm:hidden">{current.short}</span><span className="hidden sm:inline">{current.label}</span></>
        )}
        <ChevronDown size={14} className="shrink-0" />
      </button>
      {open && (
        <ul role="listbox" className="absolute right-0 z-50 mt-2 w-40 overflow-hidden rounded-xl border border-slate-200 bg-white py-1 shadow-lg">
          {LANGUAGES.map((l) => (
            <li key={l.code}>
              <button
                type="button"
                role="option"
                aria-selected={l.code === lang}
                onClick={() => { setLang(l.code); setOpen(false); }}
                className="flex w-full items-center justify-between px-3 py-2 text-left text-sm text-slate-700 hover:bg-slate-50"
              >
                {l.label}
                {l.code === lang && <Check size={15} className="text-brand-600" />}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
