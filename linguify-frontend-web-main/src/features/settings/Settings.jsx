import React, { useEffect, useRef, useState } from 'react';
import { NavLink, useNavigate, useParams, Link, useLocation } from 'react-router-dom';
import {
  UserRound, ShieldCheck, Bell, Lock, Database, Building2, School, Camera, Trash2, Loader2, Check, AlertCircle,
  Mail, KeyRound, LogOut, Download, Monitor, XCircle, CheckCircle2, Target, AtSign, Palette, Sun, Moon, Compass,
  MessageSquareHeart, Type, Briefcase,
} from 'lucide-react';
import { useTheme, TEXT_SIZES } from '../../context/ThemeContext';
import { savePreferences } from '../../api/engagement';
import { restartGuide } from '../../components/engage/WelcomeGuide';
import { FeedbackForm } from '../../components/engage/Feedback';
import AppShell, { PageHeader } from '../../components/AppShell';
import Avatar from '../../components/Avatar';
import { useAuth } from '../../context/AuthContext';
import { useI18n, LANGUAGES } from '../../i18n';
import { roleKind } from '../../utils/roles';
import {
  getProfile, saveProfile, checkUsername, uploadAvatar, removeAvatar, changePassword, requestEmailChange,
  confirmEmailChange, fetchSecurity, signOutOthers, fetchNotifications, saveNotifications,
} from '../../api/auth';
import { exportMyData, deleteMyAccount, fetchJobFields } from '../../api/portal';
import { COUNTRIES } from '../auth/Register';
import { PrivacyCard } from '../learner/LearnerInsights';
import { SharesCard, CredentialsCard } from '../learner/EvidenceSharing';
import { OrganisationPanel } from '../portal/RecruiterHub';
import InstitutionPanel from './InstitutionPanel';
import CareerProfile from '../learner/CareerProfile';
import { savePdf } from '../reports/download';
import { clearSession } from '../../utils/session';
import { BANNERS } from '../../assets/images';
import { strength, PasswordInput, StrengthMeter, MatchHint, passwordProblem } from '../../components/PasswordField';

const errText = (e, fallback) => e?.response?.data?.error || fallback;
const fmt = (d) => (d ? new Date(d).toLocaleString() : '—');

function Section({ title, text, children, danger }) {
  return (
    <section className={`card card-pad ${danger ? 'border-red-200' : ''}`}>
      <div className="mb-5">
        <h2 className={`section-title ${danger ? 'text-red-700' : ''}`}>{title}</h2>
        {text && <p className="mt-1 text-sm text-slate-500">{text}</p>}
      </div>
      {children}
    </section>
  );
}

function Msg({ msg }) {
  if (!msg) return null;
  const ok = msg.ok;
  return (
    <p role={ok ? 'status' : 'alert'} className={`mt-3 flex items-start gap-2 rounded-xl p-3 text-sm ${ok ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-700'}`}>
      {ok ? <CheckCircle2 size={16} className="mt-0.5 shrink-0" /> : <AlertCircle size={16} className="mt-0.5 shrink-0" />}{msg.text}
    </p>
  );
}

// --- profile -------------------------------------------------------------------------------------------------------

function PhotoEditor({ user, onSaved }) {
  const { t } = useI18n();
  const input = useRef(null);
  const [preview, setPreview] = useState(null);
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const choose = (f) => {
    setMsg(null);
    if (!f) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(f.type)) { setMsg({ ok: false, text: t('set.photoType') }); return; }
    if (f.size > 3 * 1024 * 1024) { setMsg({ ok: false, text: t('set.photoSize') }); return; }
    setFile(f);
    setPreview(URL.createObjectURL(f));
  };
  const upload = async () => {
    setBusy(true);
    try { const r = await uploadAvatar(file); onSaved(r.data.user); setFile(null); setPreview(null); setMsg({ ok: true, text: t('set.photoSaved') }); }
    catch (e) { setMsg({ ok: false, text: errText(e, t('set.failed')) }); }
    setBusy(false);
  };
  const remove = async () => {
    setBusy(true);
    try { const r = await removeAvatar(); onSaved(r.data.user); setMsg({ ok: true, text: t('set.photoRemoved') }); } catch (e) { setMsg({ ok: false, text: errText(e, t('set.failed')) }); }
    setBusy(false);
  };
  return (
    <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
      <div className="relative w-fit">
        {preview ? <img src={preview} alt="" className="h-24 w-24 rounded-full object-cover ring-4 ring-brand-100" /> : <Avatar user={user} size={96} className="ring-4 ring-brand-100" />}
        <button type="button" onClick={() => input.current?.click()} aria-label={t('set.photoChoose')}
          className="absolute -bottom-1 -right-1 grid h-9 w-9 place-items-center rounded-full bg-brand-gradient text-white shadow-lg ring-4 ring-white"><Camera size={16} /></button>
      </div>
      <div className="min-w-0">
        <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" onChange={(e) => choose(e.target.files?.[0])} />
        <div className="flex flex-wrap gap-2">
          {file ? (
            <>
              <button disabled={busy} onClick={upload} className="btn-primary btn-sm">{busy ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}{t('set.photoSave')}</button>
              <button disabled={busy} onClick={() => { setFile(null); setPreview(null); }} className="btn-secondary btn-sm">{t('common.cancel')}</button>
            </>
          ) : (
            <>
              <button onClick={() => input.current?.click()} className="btn-secondary btn-sm"><Camera size={14} />{t('set.photoChoose')}</button>
              {user?.avatar_version && <button disabled={busy} onClick={remove} className="btn-ghost btn-sm text-red-600"><Trash2 size={14} />{t('set.photoRemove')}</button>}
            </>
          )}
        </div>
        <p className="hint">{t('set.photoHint')}</p>
        <Msg msg={msg} />
      </div>
    </div>
  );
}

function ProfileTab() {
  const { t, setLang } = useI18n();
  const { user, updateUser } = useAuth();
  const kind = roleKind(user?.role);
  const [form, setForm] = useState(null);
  const [fields, setFields] = useState([]);
  const [name, setName] = useState({ state: 'idle' });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    getProfile().then((r) => {
      const u = r.data.user;
      updateUser(u);
      setForm({ full_name: u.full_name || '', username: u.username || '', headline: u.headline || '', bio: u.bio || '',
        institution: u.institution || '', country: u.country || '', ui_language: u.ui_language || 'en', job_field: u.job_field || '',
        ...(u.role === 'Teacher' ? { teaching_pathways: u.teaching_pathways || 'BOTH' } : {}) });
    }).catch(() => setForm({}));
    if (kind === 'learner') fetchJobFields().then((r) => setFields(r.data.fields || [])).catch(() => {});
  }, []);
  useEffect(() => {
    if (!form) return undefined;
    const u = form.username.trim().toLowerCase().replace(/^@/, '');
    if (!u || u === (user?.username || '')) { setName({ state: 'idle' }); return undefined; }
    setName({ state: 'checking' });
    const id = setTimeout(() => checkUsername(u).then((r) => setName({ state: r.data.available ? 'ok' : 'bad', reason: r.data.reason }))
      .catch(() => setName({ state: 'idle' })), 400);
    return () => clearTimeout(id);
  }, [form?.username]);
  if (!form) return <div className="skeleton h-96" />;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const save = async (e) => {
    e.preventDefault();
    setBusy(true); setMsg(null);
    try {
      const r = await saveProfile({ ...form, username: form.username.trim().replace(/^@/, '') });
      updateUser(r.data.user);
      if (form.ui_language) setLang(form.ui_language);
      setMsg({ ok: true, text: t('set.saved') });
    } catch (err) { setMsg({ ok: false, text: errText(err, t('set.failed')) }); }
    setBusy(false);
  };
  return (
    <div className="space-y-6">
      <Section title={t('set.photo')} text={kind === 'learner' ? t('set.photoPrivacy') : t('set.photoText')}>
        <PhotoEditor user={user} onSaved={updateUser} />
      </Section>
      <Section title={t('set.profile')} text={t('set.profileText')}>
        <form onSubmit={save} className="grid gap-5 md:grid-cols-2">
          <div>
            <label className="label" htmlFor="s-name">{t('common.fullName')}</label>
            <input id="s-name" className="input" required maxLength={120} value={form.full_name} onChange={set('full_name')} autoComplete="name" />
          </div>
          <div>
            <label className="label" htmlFor="s-user">{t('set.username')}</label>
            <div className="relative">
              <AtSign size={16} className="absolute left-3.5 top-3 text-slate-400" />
              <input id="s-user" className="input pl-10 pr-10" maxLength={31} value={form.username} onChange={set('username')} autoCapitalize="none" spellCheck={false} placeholder="your.name" />
              <span className="absolute right-3 top-2.5">
                {name.state === 'checking' && <Loader2 size={16} className="animate-spin text-slate-400" />}
                {name.state === 'ok' && <CheckCircle2 size={16} className="text-emerald-600" />}
                {name.state === 'bad' && <XCircle size={16} className="text-red-600" />}
              </span>
            </div>
            <p className={`hint ${name.state === 'bad' ? '!text-red-600' : ''}`}>{name.state === 'bad' ? name.reason : t('set.usernameHint')}</p>
          </div>
          <div className="md:col-span-2">
            <label className="label" htmlFor="s-head">{t('set.headline')}</label>
            <input id="s-head" className="input" maxLength={120} value={form.headline} onChange={set('headline')} placeholder={t(`set.headlineEx.${kind}`)} />
          </div>
          <div className="md:col-span-2">
            <label className="label" htmlFor="s-bio">{t('set.bio')}</label>
            <textarea id="s-bio" className="input min-h-[96px]" maxLength={500} value={form.bio} onChange={set('bio')} />
            <p className="hint text-right">{form.bio.length}/500</p>
          </div>
          {['teacher', 'recruiter'].includes(kind) || ['University Student', 'School Student'].includes(user?.role) ? (
            <div>
              <label className="label" htmlFor="s-inst">{t(kind === 'learner' ? 'set.school' : kind === 'recruiter' ? 'set.jobTitle' : 'set.institution')}</label>
              <input id="s-inst" className="input" maxLength={120} value={form.institution} onChange={set('institution')} />
            </div>
          ) : null}
          <div>
            <label className="label" htmlFor="s-country">{t('common.country')}</label>
            <select id="s-country" className="input" value={form.country} onChange={set('country')}>
              <option value="">—</option>
              {[...new Set([form.country, ...COUNTRIES].filter(Boolean))].map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="s-lang">{t('set.language')}</label>
            <select id="s-lang" className="input" value={form.ui_language} onChange={set('ui_language')}>
              {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
          </div>
          {user?.role === 'Teacher' && (
            <fieldset className="md:col-span-2">
              <legend className="label">{t('site.tpLabel')}</legend>
              <div className="grid gap-2 sm:grid-cols-3">
                {[['CEFR', 'site.tpCefr'], ['IELTS', 'site.tpIelts'], ['BOTH', 'site.tpBoth']].map(([v, k]) => (
                  <label key={v} className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2.5 text-sm ${form.teaching_pathways === v ? 'border-brand-500 bg-brand-50 text-brand-800' : 'border-slate-200 text-slate-700 hover:bg-slate-50'}`}>
                    <input type="radio" name="s-tp" value={v} checked={form.teaching_pathways === v} onChange={set('teaching_pathways')} className="accent-brand-600" />
                    {t(k)}
                  </label>
                ))}
              </div>
              <p className="hint">{t('site.tpHint')}</p>
            </fieldset>
          )}
          {kind === 'learner' && (
            <div>
              <label className="label" htmlFor="s-field">{t('jobs2.category')}</label>
              <select id="s-field" className="input !text-base" value={form.job_field} onChange={set('job_field')}>
                <option value="">{t('jobs2.allCategories')}</option>
                {fields.map((f) => <option key={f.field} value={f.field}>{f.name || f.field}</option>)}
              </select>
            </div>
          )}
          <div className="md:col-span-2 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
            <button disabled={busy || name.state === 'bad'} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />}{t('set.save')}</button>
            {kind === 'learner' && <Link to="/goal" className="btn-secondary"><Target size={16} />{t('set.goal')}</Link>}
          </div>
        </form>
        <Msg msg={msg} />
      </Section>
    </div>
  );
}

// --- security ------------------------------------------------------------------------------------------------------

export { strength };  // kept for older imports; lives in components/PasswordField

function PasswordForm() {
  const { t } = useI18n();
  const { user, saveAuthData } = useAuth();
  const [f, setF] = useState({ current: '', next: '', again: '' });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const submit = async (e) => {
    e.preventDefault();
    setMsg(null);
    if (f.next !== f.again) { setMsg({ ok: false, text: t('set.pwMismatch') }); return; }
    setBusy(true);
    try {
      const r = await changePassword({ current_password: f.current, new_password: f.next });
      saveAuthData(r.data.user, r.data.token);
      setF({ current: '', next: '', again: '' });
      setMsg({ ok: true, text: t('set.pwChanged') });
    } catch (err) { setMsg({ ok: false, text: errText(err, t('set.failed')) }); }
    setBusy(false);
  };
  return (
    <form onSubmit={submit} className="grid gap-4 md:max-w-xl">
      <div><label className="label" htmlFor="pw-c">{t('set.pwCurrent')}</label><PasswordInput id="pw-c" value={f.current} autoComplete="current-password" onChange={(e) => setF({ ...f, current: e.target.value })} /></div>
      <div>
        <label className="label" htmlFor="pw-n">{t('set.pwNew')}</label>
        <PasswordInput id="pw-n" value={f.next} autoComplete="new-password" onChange={(e) => setF({ ...f, next: e.target.value })} />
        <StrengthMeter value={f.next} touched={f.again.length > 0} context={{ email: user?.email, name: user?.full_name, username: user?.username }} />
      </div>
      <div><label className="label" htmlFor="pw-a">{t('set.pwAgain')}</label><PasswordInput id="pw-a" value={f.again} autoComplete="new-password" onChange={(e) => setF({ ...f, again: e.target.value })} /><MatchHint a={f.next} b={f.again} /></div>
      <div><button disabled={busy || !f.current || !!passwordProblem(f.next, { email: user?.email, name: user?.full_name, username: user?.username })} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <KeyRound size={16} />}{t('set.pwChange')}</button></div>
      <Msg msg={msg} />
    </form>
  );
}

function EmailForm() {
  const { t } = useI18n();
  const { user, saveAuthData } = useAuth();
  const [step, setStep] = useState(1);
  const [f, setF] = useState({ new_email: '', password: '', code: '' });
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const send = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await requestEmailChange({ new_email: f.new_email, password: f.password });
      setStep(2);
      setMsg({ ok: true, text: t('set.emailCodeSent', { email: r.data.sent_to }) + (r.data.dev_code ? ` (dev: ${r.data.dev_code})` : '') });
    } catch (err) { setMsg({ ok: false, text: errText(err, t('set.failed')) }); }
    setBusy(false);
  };
  const confirm = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(null);
    try {
      const r = await confirmEmailChange(f.code);
      saveAuthData(r.data.user, r.data.token);
      setStep(1); setF({ new_email: '', password: '', code: '' });
      setMsg({ ok: true, text: t('set.emailChanged') });
    } catch (err) { setMsg({ ok: false, text: errText(err, t('set.failed')) }); }
    setBusy(false);
  };
  return (
    <div className="md:max-w-xl">
      <p className="mb-4 flex items-center gap-2 text-sm text-slate-600"><Mail size={16} className="text-slate-400" />{t('set.emailNow')} <b className="break-all">{user?.email}</b></p>
      {step === 1 ? (
        <form onSubmit={send} className="grid gap-4">
          <div><label className="label" htmlFor="em-n">{t('set.emailNew')}</label><input id="em-n" type="email" className="input" required value={f.new_email} onChange={(e) => setF({ ...f, new_email: e.target.value })} autoComplete="email" /></div>
          <div><label className="label" htmlFor="em-p">{t('set.pwCurrent')}</label><PasswordInput id="em-p" value={f.password} autoComplete="current-password" onChange={(e) => setF({ ...f, password: e.target.value })} /></div>
          <div><button disabled={busy || !f.new_email || !f.password} className="btn-secondary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Mail size={16} />}{t('set.emailSend')}</button></div>
        </form>
      ) : (
        <form onSubmit={confirm} className="grid gap-4">
          <div><label className="label" htmlFor="em-c">{t('auth.enterCode')}</label>
            <input id="em-c" inputMode="numeric" maxLength={6} className="input text-center font-mono text-xl tracking-[0.4em]" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value.replace(/\D/g, '') })} /></div>
          <div className="flex gap-2"><button type="button" onClick={() => { setStep(1); setMsg(null); }} className="btn-secondary">{t('common.back')}</button>
            <button disabled={busy || f.code.length < 6} className="btn-primary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Check size={16} />}{t('set.emailConfirm')}</button></div>
        </form>
      )}
      <Msg msg={msg} />
    </div>
  );
}

function Sessions() {
  const { t } = useI18n();
  const { saveAuthData } = useAuth();
  const [data, setData] = useState(null);
  const [msg, setMsg] = useState(null);
  const load = () => fetchSecurity().then((r) => setData(r.data)).catch(() => setData({ sign_ins: [] }));
  useEffect(() => { load(); }, []);
  const out = async () => {
    if (!window.confirm(t('set.signOutConfirm'))) return;
    try { const r = await signOutOthers(); saveAuthData(r.data.user, r.data.token); setMsg({ ok: true, text: t('set.signedOut') }); load(); }
    catch (e) { setMsg({ ok: false, text: errText(e, t('set.failed')) }); }
  };
  if (!data) return <div className="skeleton h-40" />;
  return (
    <div>
      <div className="grid gap-3 sm:grid-cols-3">
        {[['set.lastLogin', data.last_login_at], ['set.pwLastChanged', data.password_changed_at], ['set.created', data.created_at]].map(([k, v]) => (
          <div key={k} className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">{t(k)}</div><div className="mt-1 text-sm font-semibold text-slate-800">{fmt(v)}</div></div>
        ))}
      </div>
      {data.failed_30d > 0 && <p className="mt-3 flex gap-2 rounded-xl bg-amber-50 p-3 text-sm text-amber-800"><AlertCircle size={16} className="mt-0.5 shrink-0" />{t('set.failedAttempts', { n: data.failed_30d })}</p>}
      <h3 className="mt-6 mb-2 text-sm font-semibold text-slate-700">{t('set.recentSignIns')}</h3>
      <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
        {data.sign_ins.length === 0 && <li className="p-3 text-sm text-slate-500">—</li>}
        {data.sign_ins.map((e, i) => (
          <li key={i} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
            <span className="flex items-center gap-2.5 text-slate-700"><Monitor size={16} className="text-slate-400" />{e.agent || '—'}<span className="text-xs text-slate-400">{e.ip}</span></span>
            <span className="flex items-center gap-2 text-xs text-slate-500">{fmt(e.at)}<span className={e.success ? 'badge-green' : 'badge-red'}>{t(e.success ? 'set.ok' : 'set.failedLogin')}</span></span>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button onClick={out} className="btn-secondary"><LogOut size={16} />{t('set.signOutOthers')}</button>
        <span className="text-xs text-slate-500">{t('set.signOutText')}</span>
      </div>
      <Msg msg={msg} />
    </div>
  );
}

function SecurityTab() {
  const { t } = useI18n();
  return (
    <div className="space-y-6">
      <Section title={t('set.email')} text={t('set.emailText')}><EmailForm /></Section>
      <Section title={t('set.password')} text={t('set.passwordText')}><PasswordForm /></Section>
      <Section title={t('set.sessions')} text={t('set.sessionsText')}><Sessions /></Section>
    </div>
  );
}

// --- notifications -------------------------------------------------------------------------------------------------

const NOTICE_FOR = {
  learner: ['recruiter_requests', 'teacher_messages', 'product_updates'],
  teacher: ['teacher_messages', 'product_updates'],
  recruiter: ['request_responses', 'product_updates'],
  admin: ['product_updates'],
};

function Toggle({ checked, onChange, label }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)}
      className={`relative h-6 w-11 shrink-0 rounded-full transition ${checked ? 'bg-brand-600' : 'bg-slate-300'}`}>
      <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${checked ? 'left-[22px]' : 'left-0.5'}`} />
    </button>
  );
}

function NotificationsTab() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [prefs, setPrefs] = useState(null);
  const [msg, setMsg] = useState(null);
  useEffect(() => { fetchNotifications().then((r) => setPrefs(r.data.notify)).catch(() => setPrefs({})); }, []);
  if (!prefs) return <div className="skeleton h-48" />;
  const change = async (k, v) => {
    const next = { ...prefs, [k]: v };
    setPrefs(next);
    try { setPrefs((await saveNotifications(next)).data.notify); setMsg({ ok: true, text: t('set.saved') }); } catch (e) { setMsg({ ok: false, text: errText(e, t('set.failed')) }); }
  };
  return (
    <Section title={t('set.notifications')} text={t('set.notificationsText')}>
      <ul className="divide-y divide-slate-100">
        {NOTICE_FOR[roleKind(user?.role)].map((k) => (
          <li key={k} className="flex items-start justify-between gap-4 py-4">
            <div><div className="text-sm font-semibold text-slate-800">{t(`set.n.${k}`)}</div><div className="text-sm text-slate-500">{t(`set.n.${k}Text`)}</div></div>
            <Toggle checked={!!prefs[k]} onChange={(v) => change(k, v)} label={t(`set.n.${k}`)} />
          </li>
        ))}
        <li className="flex items-start justify-between gap-4 py-4 opacity-75">
          <div><div className="text-sm font-semibold text-slate-800">{t('set.n.security')}</div><div className="text-sm text-slate-500">{t('set.n.securityText')}</div></div>
          <Toggle checked onChange={() => {}} label={t('set.n.security')} />
        </li>
      </ul>
      <Msg msg={msg} />
    </Section>
  );
}

// --- data ------------------------------------------------------------------------------------------------------------

function DataTab() {
  const { t } = useI18n();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [del, setDel] = useState({ open: false, password: '', confirm: '' });
  const [delMsg, setDelMsg] = useState(null);
  const download = async () => {
    setBusy(true); setMsg(null);
    try { await savePdf(exportMyData(), 'linguify-my-data.json'); setMsg({ ok: true, text: t('set.exportDone') }); }
    catch (e) { setMsg({ ok: false, text: t('set.failed') }); }
    setBusy(false);
  };
  const remove = async (e) => {
    e.preventDefault(); setBusy(true); setDelMsg(null);
    try {
      await deleteMyAccount({ password: del.password, confirm: del.confirm });
      clearSession();
      navigate('/', { replace: true }); window.location.reload();
    } catch (err) { setDelMsg({ ok: false, text: errText(err, t('set.failed')) }); setBusy(false); }
  };
  const admin = roleKind(user?.role) === 'admin';
  return (
    <div className="space-y-6">
      <Section title={t('set.export')} text={t('set.exportText')}>
        <button disabled={busy} onClick={download} className="btn-secondary">{busy ? <Loader2 size={16} className="animate-spin" /> : <Download size={16} />}{t('set.exportButton')}</button>
        <Msg msg={msg} />
      </Section>
      <Section title={t('set.delete')} text={t(admin ? 'set.deleteAdmin' : 'set.deleteText')} danger>
        {!admin && (!del.open ? (
          <button onClick={() => setDel({ ...del, open: true })} className="btn-sm btn border border-red-200 bg-white text-red-700 hover:bg-red-50"><Trash2 size={14} />{t('set.deleteButton')}</button>
        ) : (
          <form onSubmit={remove} className="grid gap-4 md:max-w-md">
            <p className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{t('set.deleteWarn')}</p>
            <div><label className="label" htmlFor="del-p">{t('set.pwCurrent')}</label><PasswordInput id="del-p" value={del.password} autoComplete="current-password" onChange={(e) => setDel({ ...del, password: e.target.value })} /></div>
            <div><label className="label" htmlFor="del-c">{t('set.deleteType')}</label><input id="del-c" className="input font-mono" value={del.confirm} onChange={(e) => setDel({ ...del, confirm: e.target.value })} placeholder="DELETE" /></div>
            <div className="flex gap-2">
              <button type="button" onClick={() => setDel({ open: false, password: '', confirm: '' })} className="btn-secondary">{t('common.cancel')}</button>
              <button disabled={busy || del.confirm.trim().toUpperCase() !== 'DELETE' || !del.password} className="btn-danger">{busy ? <Loader2 size={16} className="animate-spin" /> : <Trash2 size={16} />}{t('set.deleteForever')}</button>
            </div>
            <Msg msg={delMsg} />
          </form>
        ))}
      </Section>
    </div>
  );
}


// --- appearance, guide and feedback --------------------------------------------------------------------------------

function ThemePreview({ dark }) {
  return (
    <div className={`h-20 overflow-hidden rounded-lg border ${dark ? 'border-[#24304b] bg-[#0b1120]' : 'border-slate-200 bg-[#f6f7fb]'}`} aria-hidden="true">
      <div className={`h-3 ${dark ? 'bg-[#111a2e]' : 'bg-white'}`} />
      <div className="flex gap-1.5 p-2">
        <div className={`h-12 w-5 rounded ${dark ? 'bg-[#111a2e]' : 'bg-white'}`} />
        <div className={`flex-1 space-y-1.5 rounded p-1.5 ${dark ? 'bg-[#111a2e]' : 'bg-white'}`}>
          <div className={`h-1.5 w-2/3 rounded ${dark ? 'bg-slate-500' : 'bg-slate-300'}`} />
          <div className={`h-1.5 w-1/2 rounded ${dark ? 'bg-slate-600' : 'bg-slate-200'}`} />
          <div className="h-3 w-8 rounded bg-brand-500" />
        </div>
      </div>
    </div>
  );
}

function AppearanceTab() {
  const { t } = useI18n();
  const { theme, setTheme, textSize, setTextSize } = useTheme();
  const { user, updateUser } = useAuth();
  const location = useLocation();
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (location.hash === '#feedback') setTimeout(() => document.getElementById('feedback')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 150);
  }, [location.hash]);
  const choose = (id) => {
    setTheme(id);
    updateUser({ ui_prefs: { ...(user?.ui_prefs || {}), theme: id } });
    savePreferences({ theme: id }).then(() => { setSaved(true); setTimeout(() => setSaved(false), 1800); }).catch(() => {});
  };
  const options = [['light', Sun, false], ['dark', Moon, true], ['system', Monitor, null]];
  return (
    <div className="space-y-6">
      <Section title={t('ux.theme')} text={t('ux.themeText')}>
        <div role="radiogroup" aria-label={t('ux.theme')} className="grid gap-3 sm:grid-cols-3">
          {options.map(([id, Icon, dark]) => (
            <button key={id} type="button" role="radio" aria-checked={theme === id} onClick={() => choose(id)}
              className={`rounded-xl border p-3 text-left transition ${theme === id ? 'border-brand-600 ring-2 ring-brand-600/20' : 'border-slate-200 hover:border-slate-300'}`}>
              {dark === null
                ? <div className="grid grid-cols-2 gap-1"><ThemePreview dark={false} /><ThemePreview dark /></div>
                : <ThemePreview dark={dark} />}
              <div className="mt-3 flex items-center gap-2 font-semibold text-slate-900"><Icon size={17} />{t(`ux.theme.${id}`)}
                {theme === id && <Check size={16} className="ml-auto text-brand-600" />}</div>
              <p className="mt-0.5 text-sm text-slate-500">{t(`ux.theme.${id}.d`)}</p>
            </button>
          ))}
        </div>
        {saved && <p role="status" className="mt-3 text-sm text-emerald-700">{t('ux.themeSaved')}</p>}
      </Section>

      <Section title={t('ux.textSize')} text={t('ux.textSizeText')}>
        <div role="radiogroup" aria-label={t('ux.textSize')} className="flex flex-wrap gap-2">
          {Object.keys(TEXT_SIZES).map((id, n) => (
            <button key={id} type="button" role="radio" aria-checked={textSize === id} onClick={() => setTextSize(id)}
              className={`flex items-center gap-2 rounded-xl border px-4 py-2.5 font-medium transition ${textSize === id ? 'border-brand-600 bg-brand-50 text-brand-700' : 'border-slate-200 text-slate-700 hover:border-slate-300'}`}>
              <Type size={14 + n * 3} />{t(`ux.size.${id}`)}
            </button>
          ))}
        </div>
      </Section>

      <Section title={t('ux.guideTitle')} text={t('ux.guideText')}>
        <button onClick={restartGuide} className="btn-secondary"><Compass size={17} />{t('ux.showGuide')}</button>
      </Section>

      <div id="feedback" className="scroll-mt-24">
        <Section title={<span className="flex items-center gap-2"><MessageSquareHeart size={20} className="text-amber-500" />{t('ux.giveFeedback')}</span>} text={t('ux.feedbackText')}>
          <FeedbackForm context="settings" />
        </Section>
      </div>
    </div>
  );
}

function PrivacyTab() {
  const { t } = useI18n();
  return (
    <div className="space-y-6">
      <div className="grid gap-6 xl:grid-cols-2"><PrivacyCard /><CredentialsCard hasHistory /></div>
      <SharesCard />
      <p className="text-xs text-slate-500">{t('set.privacyNote')}</p>
    </div>
  );
}

/** Settings for every role: profile, sign-in and security, e-mail, privacy, organisation and the user's data. */
export default function Settings() {
  const { t } = useI18n();
  const { tab = 'profile' } = useParams();
  const { user } = useAuth();
  const kind = roleKind(user?.role);
  const tabs = [
    ['profile', 'set.profile', UserRound],
    ['security', 'set.security', ShieldCheck],
    ['notifications', 'set.notifications', Bell],
    ['appearance', 'ux.appearance', Palette],
    ...(['University Student', 'Working Professional'].includes(user?.role) ? [['career', 'site.careerTab', Briefcase]] : []),
    ...(kind === 'learner' && user?.role !== 'School Student' ? [['privacy', 'set.privacy', Lock]] : []),
    ...(kind === 'recruiter' ? [['organisation', 'set.organisation', Building2]] : []),
    ...(user?.role === 'Teacher' ? [['institution', 'inst.title', School]] : []),
    ['data', 'set.data', Database],
  ];
  const active = tabs.some(([id]) => id === tab) ? tab : 'profile';
  return (
    <AppShell>
      <PageHeader image={BANNERS.settings} title={t('set.title')} subtitle={t('set.subtitle')} eyebrow={user?.role}
        actions={<div className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-3 py-2"><Avatar user={user} size={36} />
          <div className="min-w-0 leading-tight"><div className="truncate text-sm font-semibold text-slate-900">{user?.full_name}</div><div className="truncate text-xs text-slate-500">{user?.username ? `@${user.username}` : user?.email}</div></div></div>} />
      <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <nav aria-label={t('set.title')} className="lg:sticky lg:top-24 lg:self-start">
          <ul className="flex gap-1 overflow-x-auto rounded-xl border border-slate-200 bg-white p-1.5 lg:flex-col">
            {tabs.map(([id, key, Icon]) => (
              <li key={id} className="shrink-0">
                <NavLink to={`/settings/${id}`} className={() => `flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2.5 text-sm font-medium transition ${active === id ? 'bg-brand-50 text-brand-700' : 'text-slate-600 hover:bg-slate-50'}`}>
                  <Icon size={17} />{t(key)}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0">
          {active === 'profile' && <ProfileTab />}
          {active === 'security' && <SecurityTab />}
          {active === 'notifications' && <NotificationsTab />}
          {active === 'appearance' && <AppearanceTab />}
          {active === 'career' && <CareerProfile />}
          {active === 'privacy' && <PrivacyTab />}
          {active === 'organisation' && <OrganisationPanel onSaved={() => {}} />}
          {active === 'institution' && <InstitutionPanel />}
          {active === 'data' && <DataTab />}
        </div>
      </div>
    </AppShell>
  );
}
