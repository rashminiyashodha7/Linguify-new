import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Mail, Lock, User, Globe2, ChevronRight, GraduationCap, BookOpen, Briefcase, KeyRound, AlertCircle, Clock, Loader2, RotateCw } from 'lucide-react';
import { register, sendOtp, checkOtp } from '../../api/auth';
import { PasswordInput, CodeInput, StrengthMeter, passwordProblem, PASSWORD_MIN } from '../../components/PasswordField';
import { useI18n } from '../../i18n';
import AuthLayout from './AuthLayout';
import TeacherInstitutionFields, { EMPTY_INSTITUTION } from './TeacherInstitutionFields';
import { IMAGES } from '../../assets/images';

const ACCOUNT_TYPES = [
  { id: 'student', key: 'auth.typeLearner', icon: GraduationCap },
  { id: 'Teacher', key: 'auth.typeTeacher', icon: BookOpen },
  { id: 'Recruiter', key: 'auth.typeRecruiter', icon: Briefcase },
];

// values sent to the server stay in English; only their labels are translated
const STUDENT_ROLES = [['School Student', 'auth.roleSchool'], ['University Student', 'auth.roleUniversity'],
                       ['Working Professional', 'auth.roleProfessional']];
// Fix (FR2): all five goals of the pathway rule
// a teacher chooses the assessment paths they work with (Settings can change it later)
const TEACHING_PATHWAYS = [['BOTH', 'site.tpBoth'], ['CEFR', 'site.tpCefr'], ['IELTS', 'site.tpIelts']];
const GOALS = [['IELTS Exam', 'auth.goalIelts'], ['Working Purpose', 'auth.goalWork'],
               ['Interview Preparation', 'auth.goalInterview'], ['General Improvement', 'auth.goalGeneral'],
               ['For School', 'auth.goalSchool']];

export const COUNTRIES = ['Sri Lanka', 'India', 'Maldives', 'Bangladesh', 'Pakistan', 'Nepal', 'Malaysia', 'Singapore',
  'United Arab Emirates', 'Qatar', 'Saudi Arabia', 'United Kingdom', 'Australia', 'Canada', 'Other'];

function Choice({ selected, onClick, children }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={selected}
      className={`rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
        selected ? 'border-brand-600 bg-brand-50 text-brand-800 ring-2 ring-brand-600/15' : 'border-slate-200 text-slate-700 hover:border-slate-300 hover:bg-slate-50'}`}>
      {children}
    </button>
  );
}

export default function Register() {
  const { t, lang } = useI18n();
  const [pwTouched, setPwTouched] = useState(false);
  const [step, setStep] = useState(1); // 1: account, 2: code, 3: learner profile
  const [accountType, setAccountType] = useState('student');
  const [formData, setFormData] = useState({ email: '', password: '', otp: '', role: '', goal: '', full_name: '', country: '', guardian_consent: false,
    org_name: '', org_website: '', org_registration: '' });
  // a teacher's workplace (verified by an administrator; personal e-mail is allowed, see TeacherInstitutionFields)
  const [inst, setInst] = useState(EMPTY_INSTITUTION);
  const [isLoading, setIsLoading] = useState(false);
  // one request at a time: a double tap, or the automatic check on the sixth digit together with the button, must not
  // send two codes or check the same code twice
  const busy = useRef(false);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const [teaching, setTeaching] = useState('BOTH');
  const [wait, setWait] = useState(0);       // seconds before another code may be requested
  const [info, setInfo] = useState('');
  useEffect(() => {
    if (wait <= 0) return undefined;
    const id = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(id);
  }, [wait]);
  const navigate = useNavigate();
  const total = accountType === 'student' ? 3 : 2;
  const set = (k) => (e) => setFormData({ ...formData, [k]: e.target.value });

  const handleSendOtp = async (e, again = false) => {
    e?.preventDefault();
    setError(''); setInfo('');
    setPwTouched(true);
    if (!formData.email || formData.password.length < PASSWORD_MIN) {
      setError(t('auth.fillEmailPassword'));
      return;
    }
    // a weak password is reported here, on the first step, not after the code and the profile
    const weak = passwordProblem(formData.password, { email: formData.email, name: formData.full_name });
    if (weak) {
      setError(t(weak, { n: PASSWORD_MIN }));
      document.getElementById('password')?.focus();
      return;
    }
    if (busy.current) return;
    busy.current = true;
    setIsLoading(true);
    try {
      await sendOtp(formData.email, formData.password);
      setFormData((f) => ({ ...f, otp: '' }));
      setWait(60);
      setStep(2);
      if (again) setInfo(t('ux.fp.resent'));
    } catch (err) {
      // a code was sent less than a minute ago: go to the code step anyway (it is still valid)
      if (err.response?.status === 429 && step === 1) { setStep(2); setWait(60); }
      setError(err.response?.data?.error || 'Failed to send the verification code.');
    } finally {
      busy.current = false;
      setIsLoading(false);
    }
  };

  const handleRegister = async (finalData) => {
    if (busy.current) return;
    busy.current = true;
    setIsLoading(true);
    setError('');
    try {
      const res = await register({ ...finalData, ui_language: lang });
      if (res.data.pending) {
        setPending(true);
      } else {
        navigate('/login', { state: { message: t('auth.registered') } });
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Registration failed. Please check your verification code.');
      // a code problem (wrong, expired, too many tries) is solved on the code step
      if (['missing', 'expired', 'wrong', 'locked'].includes(err.response?.data?.code)) setStep(2);
    } finally {
      busy.current = false;
      setIsLoading(false);
    }
  };

  const handleVerify = async (e, code = formData.otp) => {
    e?.preventDefault();
    if (code.length !== 6 || isLoading) return;
    setError(''); setInfo('');
    if (accountType === 'student') {
      // the code is confirmed here, so a learner never finds out at the last step that it was wrong
      if (busy.current) return;
      busy.current = true;
      setIsLoading(true);
      try { await checkOtp(formData.email.trim(), code); setStep(3); } catch (err) {
        setError(err.response?.data?.error || t('ux.fp.failed'));
        if (err.response?.data?.code !== 'wrong') setFormData((f) => ({ ...f, otp: '' }));
      }
      busy.current = false;
      setIsLoading(false);
      return;
    }
    handleRegister({ ...formData, otp: code, role: accountType, goal: 'N/A', teaching_pathways: accountType === 'Teacher' ? teaching : undefined,
      // a recruiter's organisation, verified by an administrator before they can contact learners
      organisation: accountType === 'Recruiter' ? { name: formData.org_name, website: formData.org_website, registration: formData.org_registration } : undefined,
      institution_details: accountType === 'Teacher' ? inst : undefined });
  };

  if (pending) {
    return (
      <AuthLayout image={IMAGES.registerStudents}>
        <div className="text-center">
          <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-amber-50 text-amber-600"><Clock size={32} /></div>
          <h1 className="mt-6 text-2xl font-extrabold text-slate-900">{t('auth.pendingTitle')}</h1>
          <p className="mt-3 text-slate-600 leading-relaxed">{t('auth.pendingText')}</p>
          <Link to="/" className="btn-secondary mt-8">{t('common.back')}</Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout image={IMAGES.registerStudents}>
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-extrabold text-slate-900">{t('auth.registerTitle')}</h1>
        <span className="badge-gray whitespace-nowrap shrink-0">{t('auth.step', { n: step, total })}</span>
      </div>
      <div className="mt-4 flex gap-1.5" aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <div key={i} className={`h-1.5 flex-1 rounded-full ${i < step ? 'bg-brand-600' : 'bg-slate-200'}`} />
        ))}
      </div>

      {error && (
        <div role="alert" className="mt-6 flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertCircle size={18} className="shrink-0" />{error}
        </div>
      )}

      {step === 1 && (
        <form onSubmit={handleSendOtp} className="mt-8 space-y-5">
          <fieldset>
            <legend className="label">{t('auth.accountType')}</legend>
            <div className="grid gap-2">
              {ACCOUNT_TYPES.map(({ id, key, icon: Icon }) => {
                const selected = accountType === id;
                return (
                  <button key={id} type="button" onClick={() => setAccountType(id)} aria-pressed={selected}
                    className={`flex items-center gap-3 rounded-xl border p-3.5 text-left transition ${
                      selected ? 'border-brand-600 bg-brand-50 ring-2 ring-brand-600/15' : 'border-slate-200 hover:border-slate-300'}`}>
                    <span className={`grid h-10 w-10 shrink-0 place-items-center rounded-lg ${selected ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-500'}`}>
                      <Icon size={20} />
                    </span>
                    <span>
                      <span className="block text-sm font-semibold text-slate-900">{t(key)}</span>
                      <span className="block text-xs text-slate-500">{t(`${key}Text`)}</span>
                    </span>
                  </button>
                );
              })}
            </div>
          </fieldset>

          <div>
            <label htmlFor="name" className="label">{t('common.fullName')}</label>
            <div className="relative">
              <User className="absolute left-3.5 top-3 text-slate-400" size={18} />
              <input id="name" className="input pl-11" autoComplete="name" value={formData.full_name} onChange={set('full_name')} required />
            </div>
          </div>
          <div>
            <label htmlFor="email" className="label">{t('common.email')}</label>
            <div className="relative">
              <Mail className="absolute left-3.5 top-3 text-slate-400" size={18} />
              <input id="email" type="email" className="input pl-11" autoComplete="email" value={formData.email} onChange={set('email')} required />
            </div>
          </div>
          <div>
            <label htmlFor="password" className="label">{t('common.password')}</label>
            <PasswordInput id="password" icon={Lock} minLength={8} required autoComplete="new-password" describedBy="password-hint"
              invalid={pwTouched && !!passwordProblem(formData.password, { email: formData.email, name: formData.full_name })}
              value={formData.password} onChange={set('password')} onBlur={() => formData.password && setPwTouched(true)} />
            <StrengthMeter id="password-hint" value={formData.password} touched={pwTouched}
              context={{ email: formData.email, name: formData.full_name }} />
          </div>
          <div>
            <label htmlFor="country" className="label">{t('common.country')} <span className="font-normal text-slate-400">({t('common.optional')})</span></label>
            <div className="relative">
              <Globe2 className="absolute left-3.5 top-3 text-slate-400" size={18} />
              <select id="country" className="input pl-11" value={formData.country} onChange={set('country')}>
                <option value="">—</option>
                {COUNTRIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
          </div>
          {accountType === 'Teacher' && (
            <fieldset className="space-y-3 rounded-2xl border border-slate-200 p-4">
              <legend className="px-1 text-sm font-semibold text-slate-800">{t('inst.title')}</legend>
              <TeacherInstitutionFields value={inst} onChange={setInst} email={formData.email} withDeclaration />
              <div>
                <div className="label">{t('site.tpTitle')}</div>
                <div className="grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label={t('site.tpTitle')}>
                  {TEACHING_PATHWAYS.map(([value, key]) => (
                    <Choice key={value} selected={teaching === value} onClick={() => setTeaching(value)}>{t(key)}</Choice>
                  ))}
                </div>
                <p className="hint">{t('site.tpHint')}</p>
              </div>
            </fieldset>
          )}
          {accountType === 'Recruiter' && (
            <fieldset className="space-y-3 rounded-2xl border border-slate-200 p-4">
              <legend className="px-1 text-sm font-semibold text-slate-800">{t('org.title')}</legend>
              <p className="text-xs text-slate-500">{t('org.why')}</p>
              <div><label htmlFor="org_name" className="label">{t('org.name')}</label>
                <input id="org_name" className="input" maxLength={120} value={formData.org_name} onChange={set('org_name')} required /></div>
              <div><label htmlFor="org_website" className="label">{t('org.website')}</label>
                <input id="org_website" className="input" maxLength={200} placeholder="https://www.example.lk" value={formData.org_website} onChange={set('org_website')} required /></div>
              <div><label htmlFor="org_registration" className="label">{t('org.registration')}</label>
                <input id="org_registration" className="input" maxLength={60} placeholder="PV 00012345" value={formData.org_registration} onChange={set('org_registration')} required /></div>
              <p className="text-xs text-slate-500">{t('org.emailHint')}</p>
            </fieldset>
          )}
          <button disabled={isLoading} className="btn-primary btn-lg w-full">
            {isLoading ? <><Loader2 size={18} className="animate-spin" />{t('auth.sendingCode')}</> : <>{t('auth.verifyEmail')}<ChevronRight size={18} /></>}
          </button>
          <p className="text-center text-xs text-slate-500">
            {t('auth.consent')} <Link to="/terms" className="underline">{t('landing.terms')}</Link> · <Link to="/privacy" className="underline">{t('landing.privacy')}</Link>
          </p>
        </form>
      )}

      {step === 2 && (
        <form onSubmit={handleVerify} className="mt-8 space-y-5">
          <div className="rounded-2xl border border-brand-100 bg-brand-50 p-5 text-center">
            <KeyRound className="mx-auto text-brand-600" size={30} />
            <p className="mt-2 font-semibold text-brand-900">{t('auth.checkInbox')}</p>
            <p className="mt-1 text-sm text-brand-700">{t('auth.codeSent', { email: formData.email })}</p>
          </div>
          {info && <p className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{info}</p>}
          <div>
            <label htmlFor="otp" className="label">{t('auth.enterCode')}</label>
            <CodeInput id="otp" autoFocus value={formData.otp} onChange={(v) => setFormData((f) => ({ ...f, otp: v }))}
              onComplete={accountType === 'student' ? (v) => handleVerify(null, v) : undefined} />
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={() => { setError(''); setStep(1); }} className="btn-secondary flex-1">{t('common.back')}</button>
            <button disabled={isLoading || formData.otp.length < 6} className="btn-primary flex-[2]">
              {isLoading ? <><Loader2 size={16} className="animate-spin" />{accountType === 'student' ? t('ux.fp.verifying') : t('auth.settingUp')}</>
                : accountType === 'student' ? t('common.continue') : t('auth.complete')}
            </button>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <button type="button" disabled={wait > 0 || isLoading} onClick={(e) => handleSendOtp(e, true)}
              className="inline-flex items-center gap-1.5 font-semibold text-brand-700 hover:underline disabled:cursor-not-allowed disabled:text-slate-400 disabled:no-underline">
              <RotateCw size={15} />{wait > 0 ? t('ux.fp.resendIn', { s: wait }) : t('ux.fp.resend')}
            </button>
            <span className="text-xs text-slate-500">{t('ux.fp.spam')}</span>
          </div>
        </form>
      )}

      {step === 3 && (
        <div className="mt-8 space-y-6">
          <div>
            <div className="label">{t('auth.aboutYou')}</div>
            <div className="grid gap-2">
              {STUDENT_ROLES.map(([value, key]) => (
                <Choice key={value} selected={formData.role === value} onClick={() => setFormData({ ...formData, role: value })}>{t(key)}</Choice>
              ))}
            </div>
          </div>
          <p className="-mt-3 text-xs text-slate-500">{t('goal.scope')}</p>
          {formData.role && <p className="-mt-3 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
            {t(`goal.aud.${{ 'School Student': 'secondary', 'University Student': 'tertiary', 'Working Professional': 'workplace' }[formData.role]}`)}
          </p>}
          <div>
            <div className="label">{t('auth.goal')}</div>
            <div className="grid sm:grid-cols-2 gap-2">
              {GOALS.map(([value, key]) => (
                <Choice key={value} selected={formData.goal === value} onClick={() => setFormData({ ...formData, goal: value })}>{t(key)}</Choice>
              ))}
            </div>
            <p className="mt-2 text-xs text-slate-500">{t('auth.goalNote')}</p>
          </div>
          {formData.role === 'School Student' && (
            <label className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
              <input type="checkbox" className="mt-0.5 h-4 w-4" checked={formData.guardian_consent}
                onChange={(e) => setFormData({ ...formData, guardian_consent: e.target.checked })} />
              {t('goal.guardian')}
            </label>
          )}
          <div className="flex gap-3">
            <button type="button" onClick={() => setStep(2)} className="btn-secondary flex-1">{t('common.back')}</button>
            <button disabled={isLoading || !formData.role || !formData.goal || (formData.role === 'School Student' && !formData.guardian_consent)}
              onClick={() => handleRegister(formData)} className="btn-primary flex-[2]">
              {isLoading ? t('auth.settingUp') : t('auth.complete')}
            </button>
          </div>
        </div>
      )}

      <p className="mt-8 text-center text-sm text-slate-600">
        {t('auth.haveAccount')}{' '}
        <Link to="/login" className="font-semibold text-brand-700 hover:underline">{t('common.login')}</Link>
      </p>
    </AuthLayout>
  );
}
