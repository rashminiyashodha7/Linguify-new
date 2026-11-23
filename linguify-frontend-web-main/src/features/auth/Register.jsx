import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Mail, Lock, User, Globe2, ChevronRight, GraduationCap, BookOpen, Briefcase, KeyRound, AlertCircle, Clock, Loader2 } from 'lucide-react';
import { register, sendOtp } from '../../api/auth';
import { useI18n } from '../../i18n';
import AuthLayout from './AuthLayout';

const ACCOUNT_TYPES = [
  { id: 'student', key: 'auth.typeLearner', icon: GraduationCap },
  { id: 'Teacher', key: 'auth.typeTeacher', icon: BookOpen },
  { id: 'Recruiter', key: 'auth.typeRecruiter', icon: Briefcase },
];

// values sent to the server stay in English; only their labels are translated
const STUDENT_ROLES = [['School Student', 'auth.roleSchool'], ['University Student', 'auth.roleUniversity'],
                       ['Working Professional', 'auth.roleProfessional']];
// Fix (FR2): all five goals of the pathway rule
const GOALS = [['IELTS Exam', 'auth.goalIelts'], ['Working Purpose', 'auth.goalWork'],
               ['Interview Preparation', 'auth.goalInterview'], ['General Improvement', 'auth.goalGeneral'],
               ['For School', 'auth.goalSchool']];

const COUNTRIES = ['Sri Lanka', 'India', 'Maldives', 'Bangladesh', 'Pakistan', 'Nepal', 'Malaysia', 'Singapore',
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
  const [step, setStep] = useState(1); // 1: account, 2: code, 3: learner profile
  const [accountType, setAccountType] = useState('student');
  const [formData, setFormData] = useState({ email: '', password: '', otp: '', role: '', goal: '', full_name: '', country: '' });
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);
  const navigate = useNavigate();
  const total = accountType === 'student' ? 3 : 2;
  const set = (k) => (e) => setFormData({ ...formData, [k]: e.target.value });

  const handleSendOtp = async (e) => {
    e.preventDefault();
    setError('');
    if (!formData.email || formData.password.length < 8) {
      setError(t('auth.fillEmailPassword'));
      return;
    }
    setIsLoading(true);
    try {
      await sendOtp(formData.email);
      setStep(2);
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to send the verification code.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegister = async (finalData) => {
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
    } finally {
      setIsLoading(false);
    }
  };

  const handleVerify = (e) => {
    e.preventDefault();
    if (accountType === 'student') setStep(3);
    else handleRegister({ ...formData, role: accountType, goal: 'N/A' });
  };

  if (pending) {
    return (
      <AuthLayout>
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
    <AuthLayout>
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
            <div className="relative">
              <Lock className="absolute left-3.5 top-3 text-slate-400" size={18} />
              <input id="password" type="password" minLength={8} className="input pl-11" autoComplete="new-password"
                value={formData.password} onChange={set('password')} required />
            </div>
            <p className="mt-1.5 text-xs text-slate-500">{t('auth.passwordHint')}</p>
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
          <div>
            <label htmlFor="otp" className="label">{t('auth.enterCode')}</label>
            <input id="otp" inputMode="numeric" maxLength={6} autoComplete="one-time-code"
              className="input text-center text-2xl font-mono tracking-[0.5em]" value={formData.otp}
              onChange={(e) => setFormData({ ...formData, otp: e.target.value.replace(/\D/g, '') })} />
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={() => setStep(1)} className="btn-secondary flex-1">{t('common.back')}</button>
            <button disabled={isLoading || formData.otp.length < 6} className="btn-primary flex-[2]">
              {accountType === 'student' ? t('common.continue') : (isLoading ? t('auth.settingUp') : t('auth.complete'))}
            </button>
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
          <div>
            <div className="label">{t('auth.goal')}</div>
            <div className="grid sm:grid-cols-2 gap-2">
              {GOALS.map(([value, key]) => (
                <Choice key={value} selected={formData.goal === value} onClick={() => setFormData({ ...formData, goal: value })}>{t(key)}</Choice>
              ))}
            </div>
            <p className="mt-2 text-xs text-slate-500">{t('auth.goalNote')}</p>
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={() => setStep(2)} className="btn-secondary flex-1">{t('common.back')}</button>
            <button disabled={isLoading || !formData.role || !formData.goal} onClick={() => handleRegister(formData)} className="btn-primary flex-[2]">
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
