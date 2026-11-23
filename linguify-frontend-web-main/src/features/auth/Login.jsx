import React, { useState } from 'react';
import { useNavigate, useLocation, Link } from 'react-router-dom';
import { Mail, Lock, LogIn, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { login } from '../../api/auth';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import { homeFor } from '../../utils/roles';
import AuthLayout from './AuthLayout';

export default function Login() {
  const [credentials, setCredentials] = useState({ email: '', password: '' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const { saveAuthData } = useAuth();
  const { t, setLang } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await login(credentials);
      const { user, token } = res.data;
      saveAuthData(user, token);
      if (user.ui_language) setLang(user.ui_language);
      // back to the page the user wanted, otherwise the home of their role
      const wanted = location.state?.from?.pathname;
      navigate(wanted && wanted !== '/login' ? wanted : homeFor(user.role), { replace: true });
    } catch (err) {
      // pending approval and suspension come with their own explanation from the server
      setError(err.response?.status === 403 ? err.response.data.error : t('auth.invalid'));
      setBusy(false);
    }
  };

  return (
    <AuthLayout>
      <h1 className="text-3xl font-extrabold text-slate-900">{t('auth.loginTitle')}</h1>
      <p className="mt-2 text-slate-500">{t('auth.loginText')}</p>

      {location.state?.message && (
        <div className="mt-6 flex gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          <CheckCircle2 size={18} className="shrink-0" />{location.state.message}
        </div>
      )}
      {error && (
        <div role="alert" className="mt-6 flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          <AlertCircle size={18} className="shrink-0" />{error}
        </div>
      )}

      <form onSubmit={handleLogin} className="mt-8 space-y-5">
        <div>
          <label htmlFor="email" className="label">{t('common.email')}</label>
          <div className="relative">
            <Mail className="absolute left-3.5 top-3 text-slate-400" size={18} />
            <input id="email" type="email" required autoComplete="email" className="input pl-11"
              value={credentials.email} onChange={(e) => setCredentials({ ...credentials, email: e.target.value })} />
          </div>
        </div>
        <div>
          <label htmlFor="password" className="label">{t('common.password')}</label>
          <div className="relative">
            <Lock className="absolute left-3.5 top-3 text-slate-400" size={18} />
            <input id="password" type="password" required autoComplete="current-password" className="input pl-11"
              value={credentials.password} onChange={(e) => setCredentials({ ...credentials, password: e.target.value })} />
          </div>
        </div>
        <button disabled={busy} className="btn-primary btn-lg w-full">
          {busy ? <><Loader2 size={18} className="animate-spin" />{t('auth.signingIn')}</> : <><LogIn size={18} />{t('auth.loginButton')}</>}
        </button>
      </form>

      <p className="mt-8 text-center text-sm text-slate-600">
        {t('auth.noAccount')}{' '}
        <Link to="/register" className="font-semibold text-brand-700 hover:underline">{t('auth.createOne')}</Link>
      </p>
    </AuthLayout>
  );
}
