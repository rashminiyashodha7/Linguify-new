import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Mail, KeyRound, ShieldCheck, ArrowLeft, ArrowRight, Loader2, AlertCircle, CheckCircle2, RotateCw, Check, MailCheck,
} from 'lucide-react';
import AuthLayout from './AuthLayout';
import { forgotPassword, verifyResetCode, resetPassword } from '../../api/auth';
import { PasswordInput, StrengthMeter, MatchHint, CodeInput } from '../../components/PasswordField';
import { useI18n } from '../../i18n';

const STEPS = [['ux.fp.sEmail', Mail], ['ux.fp.sCode', ShieldCheck], ['ux.fp.sPassword', KeyRound]];
const errText = (err, fallback) => err?.response?.data?.error || fallback;

function Stepper({ step }) {
  const { t } = useI18n();
  return (
    <ol className="mb-7 flex items-center gap-2" aria-label={t('ux.fp.step', { n: Math.min(step, 3) })}>
      {STEPS.map(([k, Icon], i) => {
        const n = i + 1;
        const done = step > n;
        const now = step === n;
        return (
          <li key={k} className="flex flex-1 items-center gap-2" aria-current={now ? 'step' : undefined}>
            <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-sm font-bold transition
              ${done ? 'bg-emerald-500 text-white' : now ? 'bg-brand-gradient text-white shadow-md' : 'bg-slate-100 text-slate-400'}`}>
              {done ? <Check size={16} /> : <Icon size={15} />}
            </span>
            <span className={`hidden text-xs font-semibold sm:block ${now ? 'text-slate-900' : 'text-slate-400'}`}>{t(k)}</span>
            {n < 3 && <span className={`h-0.5 flex-1 rounded-full ${done ? 'bg-emerald-400' : 'bg-slate-200'}`} aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}

function Alert({ kind = 'error', children }) {
  const tone = kind === 'error' ? 'border-red-200 bg-red-50 text-red-700' : 'border-emerald-200 bg-emerald-50 text-emerald-800';
  const Icon = kind === 'error' ? AlertCircle : CheckCircle2;
  return <div role={kind === 'error' ? 'alert' : 'status'} className={`mt-5 flex gap-2 rounded-xl border p-3 text-sm ${tone}`}><Icon size={18} className="shrink-0" />{children}</div>;
}

/** Forgotten password: 1) e-mail address, 2) six-digit code from the e-mail, 3) the new password twice.
 *  The server answers step 1 the same way whether or not an account exists, so the page never says which. */
export default function ForgotPassword() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const [step, setStep] = useState(1); // 1 e-mail, 2 code, 3 new password, 4 done
  const [email, setEmail] = useState(location.state?.email || new URLSearchParams(location.search).get('email') || '');
  const [code, setCode] = useState('');
  const [ticket, setTicket] = useState('');
  const [pw, setPw] = useState({ next: '', again: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [field, setField] = useState('');
  const [wait, setWait] = useState(0);
  const codeRef = useRef(null);

  // resend countdown
  useEffect(() => {
    if (wait <= 0) return undefined;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);

  const reset = () => { setError(''); setInfo(''); setField(''); };

  const sendCode = async (e, again = false) => {
    e?.preventDefault();
    reset();
    setBusy(true);
    try {
      const r = await forgotPassword(email.trim());
      setWait(r.data.resend_after || 60);
      setCode('');
      setStep(2);
      if (again) setInfo(t('ux.fp.resent'));
      setTimeout(() => codeRef.current?.focus(), 50);
    } catch (err) {
      if (err.response?.data?.retry_after) { setWait(err.response.data.retry_after); if (step === 1) setStep(2); }
      setError(errText(err, t('ux.fp.failed')));
      setField(err.response?.data?.field || '');
    }
    setBusy(false);
  };

  const verify = async (e, value = code, auto = false) => {
    e?.preventDefault();
    // an automatic check (six digits typed or pasted) waits for the user's click if a request is running
    if (value.length !== 6 || (busy && auto)) return;
    reset();
    setBusy(true);
    try {
      const r = await verifyResetCode(email.trim(), value);
      setTicket(r.data.reset_token);
      setStep(3);
    } catch (err) {
      setError(errText(err, t('ux.fp.failed')));
      setField('code');
      setCode('');
      codeRef.current?.focus();
    }
    setBusy(false);
  };

  const save = async (e) => {
    e.preventDefault();
    reset();
    if (pw.next !== pw.again) { setError(t('set.pwMismatch')); setField('confirm_password'); return; }
    setBusy(true);
    try {
      await resetPassword({ reset_token: ticket, new_password: pw.next, confirm_password: pw.again });
      setPw({ next: '', again: '' });
      setTicket('');
      setStep(4);
    } catch (err) {
      const c = err.response?.data?.code;
      setError(errText(err, t('ux.fp.failed')));
      if (['expired', 'used', 'invalid'].includes(c)) { setStep(1); setTicket(''); }
      else setField(err.response?.data?.field || 'new_password');
    }
    setBusy(false);
  };

  return (
    <AuthLayout>
      {step < 4 && <Stepper step={step} />}

      {step === 1 && (
        <>
          <h1 className="text-3xl font-extrabold text-slate-900">{t('ux.fp.title')}</h1>
          <p className="mt-2 text-slate-500">{t('ux.fp.text')}</p>
          {error && <Alert>{error}</Alert>}
          <form onSubmit={sendCode} className="mt-7 space-y-5" noValidate>
            <div>
              <label htmlFor="fp-email" className="label">{t('ux.fp.email')}</label>
              <div className="relative">
                <Mail className="absolute left-3.5 top-3 text-slate-400" size={18} />
                <input id="fp-email" type="email" required autoFocus autoComplete="email" autoCapitalize="none" spellCheck={false}
                  className={`input pl-11 ${field === 'email' ? '!border-red-400' : ''}`} value={email}
                  onChange={(e) => setEmail(e.target.value)} aria-invalid={field === 'email' || undefined} />
              </div>
            </div>
            <button disabled={busy || !email.includes('@')} className="btn-primary btn-lg w-full">
              {busy ? <><Loader2 size={18} className="animate-spin" />{t('ux.fp.sending')}</> : <>{t('ux.fp.send')}<ArrowRight size={18} /></>}
            </button>
          </form>
        </>
      )}

      {step === 2 && (
        <>
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-50 text-brand-600"><MailCheck size={24} /></span>
          <h1 className="mt-4 text-3xl font-extrabold text-slate-900">{t('ux.fp.codeTitle')}</h1>
          <p className="mt-2 text-slate-500">{t('ux.fp.codeText', { email: email.trim() })}</p>
          {info && <Alert kind="ok">{info}</Alert>}
          {error && <Alert>{error}</Alert>}
          <form onSubmit={verify} className="mt-7 space-y-5">
            <div>
              <label htmlFor="fp-code" className="label">{t('ux.fp.code')}</label>
              <CodeInput id="fp-code" inputRef={codeRef} autoFocus value={code} invalid={field === 'code'}
                onChange={setCode} onComplete={(v) => verify(null, v, true)} />
            </div>
            <button disabled={busy || code.length < 6} className="btn-primary btn-lg w-full">
              {busy ? <><Loader2 size={18} className="animate-spin" />{t('ux.fp.verifying')}</> : <><ShieldCheck size={18} />{t('ux.fp.verify')}</>}
            </button>
          </form>
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm">
            <button type="button" disabled={wait > 0 || busy} onClick={(e) => sendCode(e, true)}
              className="inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline disabled:cursor-not-allowed disabled:text-slate-400 disabled:no-underline">
              <RotateCw size={15} />{wait > 0 ? t('ux.fp.resendIn', { s: wait }) : t('ux.fp.resend')}
            </button>
            <button type="button" onClick={() => { reset(); setStep(1); setCode(''); }} className="font-medium text-slate-500 hover:text-slate-800">
              {t('ux.fp.otherEmail')}
            </button>
          </div>
          <p className="mt-5 rounded-xl bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">{t('ux.fp.spam')} {t('ux.fp.never')}</p>
        </>
      )}

      {step === 3 && (
        <>
          <h1 className="text-3xl font-extrabold text-slate-900">{t('ux.fp.newTitle')}</h1>
          <p className="mt-2 text-slate-500">{t('ux.fp.newText')}</p>
          {error && <Alert>{error}</Alert>}
          <form onSubmit={save} className="mt-7 space-y-5">
            {/* lets password managers save the new password under the right account */}
            <input type="email" name="username" autoComplete="username" value={email.trim()} readOnly hidden />
            <div>
              <label htmlFor="fp-new" className="label">{t('ux.fp.new')}</label>
              <PasswordInput id="fp-new" value={pw.next} autoComplete="new-password" autoFocus describedBy="fp-new-hint"
                invalid={field === 'new_password'} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
              <StrengthMeter value={pw.next} id="fp-new-hint" context={{ email: email.trim() }} touched={pw.again.length > 0} />
            </div>
            <div>
              <label htmlFor="fp-again" className="label">{t('ux.fp.again')}</label>
              <PasswordInput id="fp-again" value={pw.again} autoComplete="new-password"
                invalid={field === 'confirm_password' || (pw.again && pw.again !== pw.next)} onChange={(e) => setPw({ ...pw, again: e.target.value })} />
              <MatchHint a={pw.next} b={pw.again} />
            </div>
            <button disabled={busy || pw.next.length < 8 || pw.next !== pw.again} className="btn-primary btn-lg w-full">
              {busy ? <><Loader2 size={18} className="animate-spin" />{t('ux.fp.saving')}</> : <><KeyRound size={18} />{t('ux.fp.save')}</>}
            </button>
            <p className="text-center text-xs text-slate-500">{t('ux.fp.ticketNote')}</p>
          </form>
        </>
      )}

      {step === 4 && (
        <div className="text-center">
          <span className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-emerald-50 text-emerald-600 ring-8 ring-emerald-50/60"><CheckCircle2 size={34} /></span>
          <h1 className="mt-6 text-3xl font-extrabold text-slate-900">{t('ux.fp.doneTitle')}</h1>
          <p className="mt-3 text-slate-500 leading-relaxed">{t('ux.fp.doneText')}</p>
          <button onClick={() => navigate('/login', { replace: true, state: { message: t('ux.fp.doneMsg'), email: email.trim() } })}
            className="btn-primary btn-lg mt-8 w-full">{t('ux.fp.signIn')}<ArrowRight size={18} /></button>
        </div>
      )}

      {step < 4 && (
        <p className="mt-8 text-center text-sm">
          <Link to="/login" state={{ email: email.trim() }} className="inline-flex items-center gap-1.5 font-semibold text-slate-600 hover:text-slate-900">
            <ArrowLeft size={15} />{t('ux.fp.back')}
          </Link>
        </p>
      )}
    </AuthLayout>
  );
}
