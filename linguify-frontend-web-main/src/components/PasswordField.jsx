import React, { useState } from 'react';
import { Eye, EyeOff, Check, X } from 'lucide-react';
import { useI18n } from '../i18n';

/** Rough strength of a password, 0 (very weak) to 4 (strong). A guide only: the server applies the real rules
 *  (NIST SP 800-63B: at least 8 characters, common passwords and the user's own name refused). */
export function strength(pw) {
  if (!pw) return 0;
  let s = 0;
  if (pw.length >= 8) s += 1;
  if (pw.length >= 12) s += 1;
  if (pw.length >= 16) s += 1;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s += 0.5;
  if (/\d/.test(pw)) s += 0.5;
  if (/[^A-Za-z0-9]/.test(pw)) s += 0.5;
  if (/^(.)\1+$/.test(pw) || /^(password|qwerty|123456)/i.test(pw)) s = 0;
  return Math.min(4, Math.floor(s));
}

// The same rules as the server (identity service, account_routes.password_problem; NIST SP 800-63B), so a problem is
// shown while the password is typed, not after the whole form is sent. The server still checks again.
export const PASSWORD_MIN = 8;
export const PASSWORD_MAX = 128;
const COMMON = new Set(['password', 'password1', 'password123', '123456', '1234567', '12345678', '123456789', '1234567890',
  'qwerty', 'qwerty123', 'qwertyuiop', 'abc123', '111111', '000000', 'iloveyou', 'admin', 'admin123',
  'welcome', 'welcome1', 'letmein', 'monkey', 'dragon', 'football', 'baseball', 'sunshine', 'princess',
  'passw0rd', 'p@ssw0rd', 'p@ssword', '123123', '654321', 'superman', 'trustno1', 'linguify',
  'linguify123', 'english', 'english123', 'srilanka', 'srilanka123', 'colombo', 'colombo123',
  'asdfghjkl', 'zxcvbnm', '1q2w3e4r', '1qaz2wsx', 'qazwsx', 'changeme', 'secret', 'master', 'hello123']);

/** null when the password is acceptable, else the translation key of the reason. `context`: the e-mail, name and
 *  username of the person, which may not be part of the password. */
export function passwordProblem(pw, context = {}) {
  const p = pw || '';
  if (p.length < PASSWORD_MIN) return 'pw.tooShort';
  if (p.length > PASSWORD_MAX) return 'pw.tooLong';
  const low = p.toLowerCase();
  if (COMMON.has(low) || new Set(low).size <= 2) return 'pw.common';
  const own = [(context.email || '').split('@')[0], context.username || '', (context.name || '').replace(/\s+/g, '')]
    .map((x) => x.toLowerCase()).filter((x) => x.length >= 4);
  if (own.some((x) => low.includes(x))) return 'pw.personal';
  return null;
}

/** Password input with Linguify's own show / hide button, which is always there (the browser's own reveal button,
 *  which disappears after autofill or when the field loses focus, is hidden in index.css). `icon` puts an icon on
 *  the left, as on the sign-in and sign-up forms. */
export function PasswordInput({ id, value, onChange, onBlur, autoComplete, invalid, autoFocus, describedBy, icon: Icon, required, minLength, name }) {
  const [show, setShow] = useState(false);
  const { t } = useI18n();
  return (
    <div className="relative">
      {Icon && <Icon className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={18} aria-hidden="true" />}
      <input id={id} name={name} type={show ? 'text' : 'password'} required={required} minLength={minLength}
        className={`input pr-11 ${Icon ? 'pl-11' : ''} ${invalid ? '!border-red-400 focus:!ring-red-200' : ''}`}
        value={value} onChange={onChange} onBlur={onBlur} autoComplete={autoComplete} autoFocus={autoFocus}
        aria-invalid={invalid || undefined} aria-describedby={describedBy} spellCheck={false} autoCapitalize="none" />
      <button type="button" onClick={() => setShow((s) => !s)} aria-pressed={show}
        className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-white/10"
        aria-label={t(show ? 'set.hidePw' : 'set.showPw')} title={t(show ? 'set.hidePw' : 'set.showPw')}>
        {show ? <EyeOff size={17} /> : <Eye size={17} />}
      </button>
    </div>
  );
}

/** Six-digit code box. Accepts a pasted code with spaces, dashes or words around it ("Your code: 123 456"): only
 *  the digits are kept (the old box cut a pasted "123 456" to five digits, so the button never became active). */
export function CodeInput({ id, value, onChange, onComplete, invalid, autoFocus, inputRef }) {
  const take = (raw) => {
    const v = String(raw || '').replace(/\D/g, '').slice(0, 6);
    onChange(v);
    if (v.length === 6) onComplete?.(v);
  };
  return (
    <input id={id} ref={inputRef} inputMode="numeric" autoComplete="one-time-code" autoFocus={autoFocus}
      className={`input text-center font-mono text-2xl tracking-[0.5em] ${invalid ? '!border-red-400' : ''}`}
      value={value} aria-invalid={invalid || undefined}
      onPaste={(e) => { e.preventDefault(); take(e.clipboardData.getData('text')); }}
      onChange={(e) => take(e.target.value)} />
  );
}

const BARS = ['bg-red-500', 'bg-orange-500', 'bg-amber-500', 'bg-lime-500', 'bg-emerald-500'];

/** Four-bar strength meter with a one-line explanation (or the rules while the field is empty). When the password
 *  breaks a rule (too short, too common, contains the person's name or e-mail) the reason is shown in red at once;
 *  "too short" waits until the field is left, so it does not flash on the first key. */
export function StrengthMeter({ value, id, context, touched }) {
  const { t } = useI18n();
  const problem = value ? passwordProblem(value, context) : null;
  const show = problem && (problem !== 'pw.tooShort' || touched);
  const s = problem ? 0 : strength(value);
  return (
    <>
      <div className="mt-2 flex gap-1" aria-hidden="true">
        {[0, 1, 2, 3].map((i) => <span key={i} className={`h-1.5 flex-1 rounded-full ${value && i < Math.max(1, s) ? BARS[s] : 'bg-slate-100'}`} />)}
      </div>
      {show ? (
        <p id={id} className="mt-1.5 flex items-start gap-1.5 text-sm text-red-600" role="alert">
          <X size={15} className="mt-0.5 shrink-0" />{t(problem, { n: PASSWORD_MIN, max: PASSWORD_MAX })}</p>
      ) : (
        <p id={id} className="hint" aria-live="polite">{value && !problem ? t(`set.pwStrength${s}`) : t('set.pwRules')}</p>
      )}
    </>
  );
}

/** "Passwords match" / "do not match" under the confirmation field. */
export function MatchHint({ a, b }) {
  const { t } = useI18n();
  if (!b) return null;
  const ok = a === b;
  return (
    <p className={`mt-1.5 flex items-center gap-1.5 text-sm ${ok ? 'text-emerald-700' : 'text-red-600'}`} aria-live="polite">
      {ok ? <Check size={15} /> : <X size={15} />}{t(ok ? 'ux.fp.match' : 'set.pwMismatch')}
    </p>
  );
}
