import React, { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { useI18n } from '../i18n';

/** A centred dialog rendered into <body> (a portal), so no animated or transformed parent can move it.
 *  Esc and a click on the backdrop close it, the page behind does not scroll, focus moves into the dialog and
 *  back afterwards, and a dialog taller than the screen scrolls inside itself. */
export default function Dialog({ open = true, onClose, title, icon: Icon, subtitle, width = 'max-w-lg', children, footer, labelledBy }) {
  const { t } = useI18n();
  const box = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const before = document.activeElement;
    const key = (e) => e.key === 'Escape' && onClose?.();
    document.addEventListener('keydown', key);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const id = setTimeout(() => {
      const first = box.current?.querySelector('[autofocus], input, textarea, select, button:not([data-close])');
      (first || box.current)?.focus();
    }, 30);
    return () => {
      clearTimeout(id);
      document.removeEventListener('keydown', key);
      document.body.style.overflow = overflow;
      before?.focus?.();
    };
  }, [open]);
  if (!open) return null;
  const titleId = labelledBy || 'dialog-title';
  return createPortal(
    <div className="fixed inset-0 z-[70] flex items-start justify-center overflow-y-auto bg-slate-900/55 p-3 backdrop-blur-sm sm:items-center sm:p-6"
      onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div ref={box} tabIndex={-1} role="dialog" aria-modal="true" aria-labelledby={title ? titleId : undefined}
        className={`card my-auto flex max-h-[calc(100dvh-1.5rem)] w-full ${width} flex-col overflow-hidden outline-none animate-fade-up sm:max-h-[calc(100dvh-3rem)]`}>
        {title && (
          <div className="flex shrink-0 items-start justify-between gap-3 border-b border-slate-100 px-5 py-4 sm:px-6">
            <div className="flex min-w-0 items-center gap-3">
              {Icon && <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-600"><Icon size={20} /></span>}
              <div className="min-w-0">
                <h2 id={titleId} className="text-lg font-bold text-slate-900">{title}</h2>
                {subtitle && <p className="text-sm text-slate-500">{subtitle}</p>}
              </div>
            </div>
            <button type="button" data-close onClick={onClose} className="btn-ghost !p-2" aria-label={t('common.close')}><X size={18} /></button>
          </div>
        )}
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-6">{children}</div>
        {footer && <div className="shrink-0 border-t border-slate-100 px-5 py-3 sm:px-6">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}
