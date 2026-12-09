import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ShieldCheck, ShieldX, Loader2, Search, BadgeCheck, KeyRound } from 'lucide-react';
import { useI18n } from '../../i18n';
import { Logo, LanguageSwitcher } from '../../components/Brand';
import { verifyCode } from '../../api/portal';

const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : '—');

/** Checks a Linguify credential or the code printed on a PDF report: status, signature and the signed content.
 *  An edited PDF shows different values from the ones here. */
export default function VerifyCredential() {
  const { code: param } = useParams();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [code, setCode] = useState(param || '');
  const [state, setState] = useState(param ? 'loading' : 'idle');
  const [data, setData] = useState(null);

  useEffect(() => {
    if (!param) return;
    setState('loading');
    verifyCode(param).then((r) => { setData(r.data); setState('ok'); })
      .catch((e) => { setData(e.response?.data || null); setState(e.response?.status === 404 ? 'missing' : 'error'); });
  }, [param]);

  const p = data?.payload || {};
  const good = state === 'ok' && data.status === 'valid' && data.signature_valid;
  const Row = ({ label, value }) => <div className="flex justify-between gap-3 border-b border-slate-100 py-2 text-sm"><span className="text-slate-500">{label}</span><span className="text-right font-medium text-slate-900">{value}</span></div>;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4"><Logo to="/" /><LanguageSwitcher compact /></div>
      </header>
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-10">
        <form onSubmit={(e) => { e.preventDefault(); if (code.trim()) navigate(`/verify/${code.trim().toUpperCase()}`); }} className="card flex gap-2 p-4">
          <input className="input font-mono uppercase" placeholder="LGF-XXXX-XXXX" value={code} onChange={(e) => setCode(e.target.value)} aria-label={t('ver.code')} />
          <button className="btn-primary"><Search size={16} />{t('ver.check')}</button>
        </form>
        {state === 'idle' && <p className="text-center text-sm text-slate-500">{t('ver.intro')}</p>}
        {state === 'loading' && <div className="grid place-items-center py-16"><Loader2 className="animate-spin text-brand-600" size={36} /></div>}
        {(state === 'missing' || state === 'error') && (
          <div className="card flex items-center gap-3 p-6 text-red-700"><ShieldX size={28} />{t(state === 'missing' ? 'ver.notFound' : 'ver.error')}</div>
        )}
        {state === 'ok' && data && (
          <div className="card overflow-hidden">
            <div className={`flex items-center gap-3 p-6 text-white ${good ? 'bg-emerald-600' : 'bg-amber-600'}`}>
              {good ? <ShieldCheck size={34} /> : <ShieldX size={34} />}
              <div>
                <div className="text-xl font-extrabold">{t(good ? 'ver.valid' : `ver.st.${data.signature_valid ? data.status : 'tampered'}`)}</div>
                <div className="text-sm opacity-90">{p.code} · {t(`ver.kind.${data.kind}`)}</div>
              </div>
            </div>
            <div className="p-6">
              <Row label={t('ver.holder')} value={p.subject?.name} />
              {p.recipient && <Row label={t('ver.recipient')} value={p.recipient} />}
              <Row label={t('ver.issued')} value={fmtDate(data.issued_at)} />
              <Row label={t('ver.validUntil')} value={fmtDate(data.expires_at)} />
              {data.revoked_at && <Row label={t('ver.revoked')} value={fmtDate(data.revoked_at)} />}
              {p.general && <Row label={t('ver.general')} value={`CEFR ${p.general.level} · ${p.general.scale} ${p.general.score} · ${t('ver.sessions', { n: p.general.sessions })}`} />}
              {p.workplace && <Row label={t('ver.workplace')} value={`CEFR ${p.workplace.level} · ${p.workplace.scale} ${p.workplace.score} · ${t('ver.sessions', { n: p.workplace.sessions })}`} />}
              {p.session && <Row label={t('ver.session')} value={`${p.session.date} · CEFR ${p.session.level} · ${p.session.score}`} />}
              {p.workplace_scales?.length > 0 && (
                <div className="mt-4">
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">{t('pub.scales')}</div>
                  <ul className="space-y-1 text-sm">
                    {p.workplace_scales.map((s) => (
                      <li key={s.key} className="flex justify-between"><span>{t(`wp.c.${s.key}`)}</span>
                        <span className="text-slate-600">{s.level}{s.verified_answers > 0 && <BadgeCheck size={13} className="ml-1 inline text-emerald-600" />}</span></li>
                    ))}
                  </ul>
                </div>
              )}
              {p.evidence && <p className="mt-4 text-xs text-slate-500">{t('ver.evidence', { n: p.evidence.sessions, s: p.evidence.screening_sessions, first: p.evidence.first_assessed, last: p.evidence.last_assessed })}</p>}
              <p className="mt-4 text-xs leading-relaxed text-slate-500" lang="en">{p.statement}</p>
              <details className="mt-4 text-xs text-slate-500">
                <summary className="flex cursor-pointer items-center gap-1.5 font-medium text-slate-700"><KeyRound size={13} />{t('ver.technical')}</summary>
                <p className="mt-2">{t('ver.technicalText')}</p>
                <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-slate-900 p-3 text-[11px] text-slate-100">{JSON.stringify(data.credential, null, 2)}</pre>
                <pre className="mt-2 overflow-auto rounded-lg bg-slate-100 p-3 text-[11px]">{JSON.stringify(data.public_key, null, 2)}</pre>
              </details>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
