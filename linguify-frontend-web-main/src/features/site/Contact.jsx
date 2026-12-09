import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Send, Loader2, CheckCircle2, LifeBuoy, School, Briefcase, ShieldCheck, Clock } from 'lucide-react';
import PublicLayout from '../../components/PublicLayout';
import { sendContact } from '../../api/portal';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';

const TOPICS = ['general', 'support', 'schools', 'recruiters', 'privacy', 'press'];

/** The public Contact page. Messages go to the administrators (Admin > Feedback > Contact messages). */
export default function Contact() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [form, setForm] = useState({ name: user?.full_name || '', email: user?.email || '', organization: '', topic: 'general', message: '', website: '' });
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setError('');
    try { await sendContact(form); setSent(true); } catch (err) { setError(err.response?.data?.error || t('site.contact.failed')); }
    setBusy(false);
  };

  const info = [
    [LifeBuoy, 'site.contact.iSupport', 'site.contact.iSupportT'],
    [School, 'site.contact.iSchools', 'site.contact.iSchoolsT'],
    [Briefcase, 'site.contact.iRecruiters', 'site.contact.iRecruitersT'],
    [ShieldCheck, 'site.contact.iPrivacy', 'site.contact.iPrivacyT'],
  ];

  return (
    <PublicLayout>
      <section className="border-b border-slate-200 bg-white">
        <div className="container-page py-12">
          <p className="text-sm font-semibold uppercase tracking-wider text-brand-700">{t('nav.contact')}</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{t('site.contact.title')}</h1>
          <p className="mt-3 max-w-2xl text-lg text-slate-600">{t('site.contact.lead')}</p>
        </div>
      </section>
      <section className="bg-slate-50">
        <div className="container-page grid gap-8 py-12 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="card p-6 sm:p-8">
            {sent ? (
              <div className="py-8 text-center">
                <CheckCircle2 size={40} className="mx-auto text-emerald-600" />
                <h2 className="mt-4 text-xl font-semibold text-slate-900">{t('site.contact.sentTitle')}</h2>
                <p className="mx-auto mt-2 max-w-md text-slate-600">{t('site.contact.sentText')}</p>
                <Link to="/" className="btn-secondary mt-6">{t('site.contact.backHome')}</Link>
              </div>
            ) : (
              <form onSubmit={submit} className="grid gap-5 sm:grid-cols-2" noValidate={false}>
                <div>
                  <label className="label" htmlFor="c-name">{t('common.fullName')}</label>
                  <input id="c-name" className="input" required maxLength={120} autoComplete="name" value={form.name} onChange={set('name')} />
                </div>
                <div>
                  <label className="label" htmlFor="c-email">{t('site.contact.email')}</label>
                  <input id="c-email" type="email" className="input" required maxLength={160} autoComplete="email" value={form.email} onChange={set('email')} />
                </div>
                <div>
                  <label className="label" htmlFor="c-org">{t('site.contact.organization')}</label>
                  <input id="c-org" className="input" maxLength={120} autoComplete="organization" value={form.organization} onChange={set('organization')} />
                </div>
                <div>
                  <label className="label" htmlFor="c-topic">{t('site.contact.topic')}</label>
                  <select id="c-topic" className="input" value={form.topic} onChange={set('topic')}>
                    {TOPICS.map((k) => <option key={k} value={k}>{t(`site.topic.${k}`)}</option>)}
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label className="label" htmlFor="c-msg">{t('site.contact.message')}</label>
                  <textarea id="c-msg" className="input min-h-[10rem] resize-y" required minLength={10} maxLength={4000} value={form.message} onChange={set('message')} />
                  <p className="hint text-right">{form.message.length}/4000</p>
                </div>
                {/* left empty by people; robots fill it in */}
                <div className="hidden" aria-hidden="true">
                  <label htmlFor="c-website">Website</label>
                  <input id="c-website" tabIndex={-1} autoComplete="off" value={form.website} onChange={set('website')} />
                </div>
                {error && <p role="alert" className="sm:col-span-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-5 sm:col-span-2">
                  <p className="max-w-md text-xs text-slate-500">{t('site.contact.privacy')} <Link to="/privacy" className="underline">{t('landing.privacy')}</Link></p>
                  <button disabled={busy} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}{t('site.contact.send')}</button>
                </div>
              </form>
            )}
          </div>
          <aside className="space-y-4">
            <div className="card p-5">
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900"><Clock size={16} className="text-slate-500" />{t('site.contact.timesTitle')}</h2>
              <p className="mt-1.5 text-sm text-slate-600">{t('site.contact.timesText')}</p>
            </div>
            <ul className="card divide-y divide-slate-100">
              {info.map(([Icon, title, text]) => (
                <li key={title} className="flex gap-3 p-5">
                  <Icon size={18} className="mt-0.5 shrink-0 text-slate-500" />
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">{t(title)}</h3>
                    <p className="mt-0.5 text-sm text-slate-600">{t(text)}</p>
                  </div>
                </li>
              ))}
            </ul>
          </aside>
        </div>
      </section>
    </PublicLayout>
  );
}
