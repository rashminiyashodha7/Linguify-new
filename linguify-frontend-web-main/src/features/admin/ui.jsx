import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { X, Inbox } from 'lucide-react';
import { useI18n } from '../../i18n';

// Shared building blocks of the admin console (same design system as the rest of Linguify)

const LOCALES = { en: 'en-GB', si: 'si-LK', ta: 'ta-LK' };

// The services store UTC times without a zone; mark them as UTC so the browser shows local time
export const toDate = (iso) => {
  if (!iso) return null;
  const s = String(iso);
  return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) || s.length <= 10 ? s : `${s}Z`);
};

export function useFormat() {
  const { lang, t } = useI18n();
  const locale = LOCALES[lang] || 'en-GB';
  return {
    t,
    date: (iso) => (iso ? toDate(iso).toLocaleDateString(locale, { day: 'numeric', month: 'short', year: 'numeric' }) : '—'),
    dateTime: (iso) => (iso ? toDate(iso).toLocaleString(locale, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—'),
    lkr: (n) => `LKR ${Number(n || 0).toLocaleString('en-LK', { maximumFractionDigits: 2 })}`,
    money: (n, cur = 'LKR') => (String(cur).toUpperCase() === 'USD'
      ? `USD ${Number(n || 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
      : `LKR ${Number(n || 0).toLocaleString('en-LK', { maximumFractionDigits: 2 })}`),
    num: (n) => (n == null ? '—' : Number(n).toLocaleString('en-LK')),
    role: (r) => t(`admin.role.${r}`) === `admin.role.${r}` ? r : t(`admin.role.${r}`),
    status: (s) => t(`admin.status.${s}`) === `admin.status.${s}` ? s : t(`admin.status.${s}`),
    flag: (f) => t(`admin.flag.${f}`) === `admin.flag.${f}` ? f : t(`admin.flag.${f}`),
    part: (p) => (p ? t('dash.part', { n: String(p).replace('part_', '') }) : '—'),
  };
}

export const ROLES = ['School Student', 'University Student', 'Working Professional', 'Teacher', 'Recruiter', 'Admin'];
export const CRITERIA = ['fluency_coherence', 'lexical_resource', 'grammar'];
export const STATUS_BADGE = { active: 'badge-green', pending: 'badge-amber', suspended: 'badge-red' };
export const PAYMENT_BADGE = { paid: 'badge-green', pending: 'badge-amber' };
export const LEVEL_BADGE = { C2: 'badge-green', C1: 'badge-green', B2: 'badge-green', B1: 'badge-amber', A2: 'badge-red', A1: 'badge-red' };
export const scaleOf = (pathway) => (String(pathway).toUpperCase() === 'IELTS' ? '0–9' : '0–100');
export const errorText = (e, fallback) => e?.response?.data?.error || e?.response?.data?.message || fallback;

export function Stat({ icon: Icon, label, value, hint, tone = 'brand' }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm font-medium text-slate-500">{label}</span>
        <Icon size={18} className="shrink-0 text-slate-400" aria-hidden="true" />
      </div>
      <div className="mt-2 text-2xl font-bold tracking-tight text-slate-900 break-words">{value ?? '—'}</div>
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </div>
  );
}

export function Panel({ title, children, right, className = '' }) {
  return (
    <div className={`card card-pad ${className}`}>
      {(title || right) && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          {title && <h2 className="section-title">{title}</h2>}{right}
        </div>
      )}
      {children}
    </div>
  );
}

export function Empty({ children }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 py-10 text-center text-sm text-slate-500">
      <Inbox size={22} className="text-slate-400" />{children}
    </div>
  );
}

export function Loading() {
  return <div className="card h-48 animate-pulse bg-slate-100" />;
}

export function Notice({ tone = 'brand', children, onClose }) {
  if (!children) return null;
  const tones = { brand: 'bg-brand-50 text-brand-800 border-brand-100', red: 'bg-red-50 text-red-700 border-red-100',
                  green: 'bg-emerald-50 text-emerald-800 border-emerald-100', amber: 'bg-amber-50 text-amber-800 border-amber-100' };
  return (
    <div className={`mb-4 flex items-start justify-between gap-3 rounded-xl border p-3 text-sm ${tones[tone]}`} role="status">
      <div className="min-w-0 break-words">{children}</div>
      {onClose && <button onClick={onClose} className="shrink-0 opacity-60 hover:opacity-100" aria-label="Close"><X size={16} /></button>}
    </div>
  );
}

// Segmented control for sub-views and filters
export function Segmented({ value, onChange, options }) {
  return (
    <div className="inline-flex flex-wrap rounded-xl bg-slate-100 p-1">
      {options.map((o) => (
        <button key={o.value} onClick={() => onChange(o.value)}
          className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${value === o.value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-800'}`}>
          {o.label}{o.count != null && <span className="ml-1.5 text-slate-400">{o.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Pager({ page, pages, onPage }) {
  const { t } = useI18n();
  if (pages <= 1) return null;
  return (
    <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
      <span>{t('admin.page', { page, pages })}</span>
      <div className="flex gap-2">
        <button disabled={page <= 1} onClick={() => onPage(page - 1)} className="btn-secondary btn-sm">{t('admin.previous')}</button>
        <button disabled={page >= pages} onClick={() => onPage(page + 1)} className="btn-secondary btn-sm">{t('admin.next')}</button>
      </div>
    </div>
  );
}

function useEscape(onClose) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
}

export function Modal({ title, onClose, children, width = 'max-w-lg' }) {
  const { t } = useI18n();
  useEscape(onClose);
  return createPortal(
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4 backdrop-blur-sm" role="dialog" aria-modal="true"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`card w-full ${width} max-h-[90vh] overflow-y-auto p-6`}>
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="section-title">{title}</h2>
          <button onClick={onClose} className="btn-ghost !p-2" aria-label={t('common.close')}><X size={18} /></button>
        </div>
        {children}
      </div>
    </div>,
    document.body,
  );
}

export function Drawer({ title, subtitle, onClose, children }) {
  const { t } = useI18n();
  useEscape(onClose);
  return createPortal(
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm" role="dialog" aria-modal="true"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="flex h-full w-full max-w-4xl flex-col bg-slate-50 shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 bg-white px-4 py-4 sm:px-6">
          <div className="min-w-0">
            <h2 className="truncate text-xl font-bold text-slate-900">{title}</h2>
            {subtitle && <div className="mt-0.5 truncate text-sm text-slate-500">{subtitle}</div>}
          </div>
          <button onClick={onClose} className="btn-ghost !p-2" aria-label={t('common.close')}><X size={20} /></button>
        </div>
        <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">{children}</div>
      </div>
    </div>,
    document.body,
  );
}

// Simple table with the console's styling; columns: [{ key, label, className, render }]
export function Table({ columns, rows, rowKey = 'id', onRowClick, empty }) {
  if (!rows?.length) return <Empty>{empty}</Empty>;
  return (
    <div className="-mx-6 overflow-x-auto px-6">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
            {columns.map((c) => <th key={c.key} className={`py-3 pr-4 whitespace-nowrap ${c.className || ''}`}>{c.label}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {rows.map((r) => (
            <tr key={r[rowKey]} onClick={onRowClick ? () => onRowClick(r) : undefined}
              className={`hover:bg-slate-50 ${onRowClick ? 'cursor-pointer' : ''}`}>
              {columns.map((c) => <td key={c.key} className={`py-3 pr-4 align-top ${c.className || ''}`}>{c.render ? c.render(r) : r[c.key] ?? '—'}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Label/value list used on the user page
export function Facts({ items }) {
  return (
    <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
      {items.filter(Boolean).map(([label, value]) => (
        <div key={label} className="flex justify-between gap-3 border-b border-slate-100 pb-2">
          <dt className="text-slate-500">{label}</dt><dd className="text-right font-medium text-slate-900 break-all">{value ?? '—'}</dd>
        </div>
      ))}
    </dl>
  );
}

// Fills the days with no data so trend charts show a continuous 30-day axis
export function last30Days(rows, key) {
  const map = Object.fromEntries((rows || []).map((r) => [String(r.date).slice(0, 10), r[key]]));
  const out = [];
  const today = new Date();
  for (let i = 29; i >= 0; i -= 1) {
    const d = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - i));
    const iso = d.toISOString().slice(0, 10);
    out.push({ date: iso.slice(5), [key]: map[iso] || 0 });
  }
  return out;
}
