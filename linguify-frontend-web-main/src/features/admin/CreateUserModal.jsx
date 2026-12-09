import React, { useState } from 'react';
import { Copy, Check, KeyRound } from 'lucide-react';
import { createUser } from '../../api/admin';
import { Modal, Notice, useFormat, ROLES, errorText } from './ui';

// Shows a one-time password with a copy button (used after creating an account or resetting a password)
export function PasswordReveal({ email, password }) {
  const { t } = useFormat();
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(password); setCopied(true); setTimeout(() => setCopied(false), 2000); } catch { /* clipboard blocked */ }
  };
  return (
    <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
      <div className="mb-2 flex items-center gap-2 font-semibold"><KeyRound size={16} />{t('admin.tempPasswordFor', { email })}</div>
      <div className="flex items-center gap-2">
        <code className="flex-1 rounded-lg border border-emerald-200 bg-white px-3 py-2 font-mono text-base tracking-wide text-slate-900 break-all">{password}</code>
        <button onClick={copy} className="btn-secondary btn-sm">{copied ? <Check size={14} /> : <Copy size={14} />}{copied ? t('admin.copied') : t('admin.copy')}</button>
      </div>
      <p className="mt-2 text-xs">{t('admin.tempPasswordNote')}</p>
    </div>
  );
}

export default function CreateUserModal({ onClose, onCreated }) {
  const { t, role } = useFormat();
  const [form, setForm] = useState({ full_name: '', email: '', role: 'Teacher', pathway: 'CEFR', country: '', password: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [created, setCreated] = useState(null);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = await createUser(form);
      setCreated(res.data);
      onCreated?.(res.data.user);
    } catch (err) {
      setError(errorText(err, t('admin.actionFailed')));
    } finally {
      setBusy(false);
    }
  };

  if (created) {
    return (
      <Modal title={t('admin.accountCreated')} onClose={onClose}>
        <p className="mb-4 text-sm text-slate-600">{t('admin.accountCreatedText', { email: created.user.email, role: role(created.user.role) })}</p>
        {created.temporary_password ? <PasswordReveal email={created.user.email} password={created.temporary_password} />
          : <Notice tone="green">{t('admin.ownPasswordSet')}</Notice>}
        <div className="mt-5 flex justify-end"><button onClick={onClose} className="btn-primary">{t('common.close')}</button></div>
      </Modal>
    );
  }

  const minimum = form.role === 'Admin' ? 12 : 8;
  return (
    <Modal title={t('admin.createAccount')} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-sm text-slate-500">{t('admin.createIntro')}</p>
        {error && <Notice tone="red">{error}</Notice>}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2"><label className="label" htmlFor="cu-name">{t('common.fullName')}</label>
            <input id="cu-name" className="input" value={form.full_name} onChange={set('full_name')} /></div>
          <div className="sm:col-span-2"><label className="label" htmlFor="cu-email">{t('common.email')}</label>
            <input id="cu-email" type="email" required className="input" value={form.email} onChange={set('email')} /></div>
          <div><label className="label" htmlFor="cu-role">{t('admin.colRole')}</label>
            <select id="cu-role" className="input" value={form.role} onChange={set('role')}>
              {ROLES.map((r) => <option key={r} value={r}>{role(r)}</option>)}
            </select></div>
          <div><label className="label" htmlFor="cu-path">{t('admin.colPathway')}</label>
            <select id="cu-path" className="input" value={form.pathway} onChange={set('pathway')}>
              <option value="CEFR">CEFR</option><option value="IELTS">IELTS</option>
            </select></div>
          <div className="sm:col-span-2"><label className="label" htmlFor="cu-country">{t('common.country')} <span className="font-normal text-slate-400">({t('common.optional')})</span></label>
            <input id="cu-country" className="input" value={form.country} onChange={set('country')} /></div>
          <div className="sm:col-span-2"><label className="label" htmlFor="cu-pass">{t('common.password')} <span className="font-normal text-slate-400">({t('common.optional')})</span></label>
            <input id="cu-pass" type="password" autoComplete="new-password" minLength={minimum} className="input" value={form.password} onChange={set('password')}
              placeholder={t('admin.passwordPlaceholder', { n: minimum })} /></div>
        </div>
        {form.role === 'Admin' && <Notice tone="amber">{t('admin.adminWarning')}</Notice>}
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary">{t('common.cancel')}</button>
          <button type="submit" disabled={busy} className="btn-primary">{busy ? t('common.loading') : t('admin.createAccount')}</button>
        </div>
      </form>
    </Modal>
  );
}
