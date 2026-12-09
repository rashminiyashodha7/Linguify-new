import React, { useState } from 'react';
import { Download, Loader2 } from 'lucide-react';
import { useI18n } from '../../i18n';

/** Saves the PDF an API call returned (axios, responseType blob). */
export async function savePdf(request, fallbackName) {
  const res = await request;
  const cd = res.headers?.['content-disposition'] || '';
  const m = /filename="?([^";]+)"?/i.exec(cd);
  const url = URL.createObjectURL(new Blob([res.data], { type: res.data?.type || 'application/pdf' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = m ? m[1] : fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

/** The error message of a failed call; a blob response carries its JSON error as text. */
export async function errorText(err, fallback) {
  const data = err?.response?.data;
  if (data instanceof Blob) {
    try { return JSON.parse(await data.text()).error || fallback; } catch { return fallback; }
  }
  return data?.error || fallback;
}

export function PdfButton({ make, filename, label, className = 'btn-secondary' }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const run = async () => {
    setBusy(true);
    setError('');
    try {
      await savePdf(make(), filename);
    } catch (e) {
      setError(await errorText(e, t('rep.pdfError')));
    } finally {
      setBusy(false);
    }
  };
  return (
    <span className="inline-flex flex-col items-end">
      <button type="button" onClick={run} disabled={busy} className={className}>
        {busy ? <Loader2 size={16} className="animate-spin" /> : <Download size={16} />}
        {busy ? t('rep.preparing') : (label || t('rep.downloadPdf'))}
      </button>
      {error && <span className="mt-1 max-w-xs text-right text-xs text-red-600">{error}</span>}
    </span>
  );
}
