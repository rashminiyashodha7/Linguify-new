import React, { useEffect, useRef, useState } from 'react';
import {
  Link2, Copy, Check, ExternalLink, Linkedin, FileText, Upload, Download, Trash2, Loader2, AlertTriangle, UserSquare2,
} from 'lucide-react';
import { getShare, setShare, updateProfile } from '../../api/auth';
import { fetchMyCv, uploadMyCv, deleteMyCv, downloadMyCv, saveBlob } from '../../api/portal';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import usePublicUrl from '../../utils/publicUrl';
import { CardTitle } from './LearnerInsights';

const errText = (e, fallback) => e?.response?.data?.error || fallback;
const kb = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

export function CopyField({ value, label }) {
  const { t } = useI18n();
  const [done, setDone] = useState(false);
  const copy = async () => {
    try { await navigator.clipboard.writeText(value); } catch {
      const el = document.createElement('textarea'); el.value = value; document.body.appendChild(el); el.select();
      document.execCommand('copy'); el.remove();
    }
    setDone(true); setTimeout(() => setDone(false), 1600);
  };
  return (
    <div className="flex gap-2">
      <input readOnly value={value} aria-label={label} className="input !py-2 font-mono text-xs" onFocus={(e) => e.target.select()} />
      <button type="button" onClick={copy} className="btn-secondary btn-sm shrink-0 !px-3">
        {done ? <><Check size={14} className="text-emerald-600" />{t('site.copied')}</> : <><Copy size={14} />{t('site.copy')}</>}
      </button>
    </div>
  );
}

/** One place for everything a recruiter or a LinkedIn visitor sees: the learner's permanent profile link (always
 *  the latest results, never a new link to make), their LinkedIn profile and their current CV. Adults only. */
export default function CareerProfile({ level }) {
  const { t } = useI18n();
  const { user, updateUser } = useAuth();
  const site = usePublicUrl();
  const [share, setShareState] = useState(null);
  const [cv, setCv] = useState(undefined);
  const [linkedin, setLinkedin] = useState(user?.linkedin_url || '');
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState(null);
  const fileRef = useRef(null);
  const adult = user?.role === 'University Student' || user?.role === 'Working Professional';

  useEffect(() => {
    if (!adult) return;
    getShare().then((r) => setShareState(r.data)).catch(() => setShareState({ enabled: false }));
    fetchMyCv().then((r) => setCv(r.data.cv)).catch(() => setCv(null));
  }, [adult]);
  useEffect(() => { setLinkedin(user?.linkedin_url || ''); }, [user?.linkedin_url]);
  if (!adult) return null;

  const url = share?.path ? `${(site.public_url || window.location.origin).replace(/\/$/, '')}${share.path}` : '';
  const say = (tone, text) => setMsg({ tone, text });

  const makeLink = async () => {
    setBusy('link');
    try { setShareState((await setShare({ enabled: true })).data); } catch (e) { say('red', errText(e, t('site.failed'))); }
    setBusy('');
  };
  const saveLinkedin = async (e) => {
    e.preventDefault();
    setBusy('linkedin'); setMsg(null);
    try {
      const r = await updateProfile({ linkedin_url: linkedin.trim() || null });
      updateUser({ linkedin_url: r.data.user.linkedin_url }); setLinkedin(r.data.user.linkedin_url || '');
      say('green', t('site.linkedinSaved'));
    } catch (err) { say('red', errText(err, t('site.failed'))); }
    setBusy('');
  };
  const upload = async (file) => {
    if (!file) return;
    setBusy('cv'); setMsg(null);
    try { setCv((await uploadMyCv(file)).data.cv); say('green', t('site.cvSaved')); } catch (e) { say('red', errText(e, t('site.failed'))); }
    setBusy('');
    if (fileRef.current) fileRef.current.value = '';
  };
  const remove = async () => {
    if (!window.confirm(t('site.cvConfirmDelete'))) return;
    setBusy('cv');
    try { await deleteMyCv(); setCv(null); } catch (e) { say('red', errText(e, t('site.failed'))); }
    setBusy('');
  };
  const addToLinkedin = () => {
    const now = new Date();
    const p = new URLSearchParams({ startTask: 'CERTIFICATION_NAME', name: `Spoken English profile${level ? `: CEFR ${level}` : ''}`,
      organizationName: 'Linguify', issueYear: now.getFullYear(), issueMonth: now.getMonth() + 1 });
    if (site.public) p.set('certUrl', url);
    window.open(`https://www.linkedin.com/profile/add?${p.toString()}`, '_blank', 'noopener');
  };

  return (
    <section className="card card-pad" aria-labelledby="career-profile">
      <CardTitle icon={UserSquare2} subtitle={t('site.cpText')}><span id="career-profile">{t('site.cpTitle')}</span></CardTitle>
      {msg && <p className={`mb-3 rounded-lg px-3 py-2 text-sm ${msg.tone === 'green' ? 'bg-emerald-50 text-emerald-800' : 'bg-red-50 text-red-700'}`} role="status">{msg.text}</p>}

      <div className="divide-y divide-slate-200 dark:divide-[#24304b]">
        {/* 1. the permanent profile link */}
        <div className="pb-4">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800"><Link2 size={15} className="text-slate-400" />{t('site.cpLink')}</h3>
          {share === null ? <div className="mt-2 h-9 animate-pulse rounded-lg bg-slate-100" /> : share.enabled ? (
            <>
              <p className="mt-1 text-xs text-slate-500">{t('site.cpLinkText')}</p>
              <div className="mt-2"><CopyField value={url} label={t('site.cpLink')} /></div>
              <div className="mt-2 flex flex-wrap gap-2">
                <a href={share.path} target="_blank" rel="noopener noreferrer" className="btn-secondary btn-sm"><ExternalLink size={14} />{t('site.open')}</a>
                <button type="button" onClick={addToLinkedin} className="btn btn-sm bg-[#0a66c2] text-white hover:bg-[#004182]"><Linkedin size={14} />{t('site.addLinkedin')}</button>
              </div>
              {site.public === false && (
                <p className="mt-2 flex gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                  <AlertTriangle size={14} className="mt-0.5 shrink-0" />{t('site.notPublic', { url: site.public_url })}
                </p>
              )}
            </>
          ) : (
            <>
              <p className="mt-1 text-xs text-slate-500">{t('site.cpLinkNone')}</p>
              <button type="button" onClick={makeLink} disabled={busy === 'link'} className="btn-primary btn-sm mt-2">
                {busy === 'link' ? <Loader2 size={14} className="animate-spin" /> : <Link2 size={14} />}{t('site.cpMake')}
              </button>
            </>
          )}
        </div>

        {/* 2. LinkedIn profile */}
        <form onSubmit={saveLinkedin} className="py-4">
          <label htmlFor="cp-linkedin" className="flex items-center gap-2 text-sm font-semibold text-slate-800"><Linkedin size={15} className="text-slate-400" />{t('site.linkedin')}</label>
          <p className="mt-1 text-xs text-slate-500">{t('site.linkedinText')}</p>
          <div className="mt-2 flex gap-2">
            <input id="cp-linkedin" className="input !py-2" inputMode="url" placeholder="https://www.linkedin.com/in/your-name" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} />
            <button className="btn-secondary btn-sm shrink-0" disabled={busy === 'linkedin' || linkedin.trim() === (user?.linkedin_url || '')}>{t('common.save')}</button>
          </div>
          {user?.linkedin_url && <a href={user.linkedin_url} target="_blank" rel="noopener noreferrer" className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"><ExternalLink size={12} />{t('site.viewLinkedin')}</a>}
        </form>

        {/* 3. CV */}
        <div className="pt-4">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800"><FileText size={15} className="text-slate-400" />{t('site.cv')}</h3>
          <p className="mt-1 text-xs text-slate-500">{t('site.cvText')}</p>
          {cv === undefined ? <div className="mt-2 h-12 animate-pulse rounded-lg bg-slate-100" /> : cv ? (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium text-slate-900">{cv.filename}</div>
                <div className="text-xs text-slate-500">{kb(cv.size)} · {t('site.cvUpdated', { date: new Date(cv.uploaded_at).toLocaleDateString() })}{cv.downloads ? ` · ${t('site.cvDownloads', { n: cv.downloads })}` : ''}</div>
              </div>
              <div className="flex gap-1.5">
                <button type="button" onClick={() => downloadMyCv().then((r) => saveBlob(r, cv.filename))} className="btn-secondary btn-sm !px-2.5" title={t('site.download')} aria-label={t('site.download')}><Download size={14} /></button>
                <button type="button" onClick={() => fileRef.current?.click()} disabled={busy === 'cv'} className="btn-secondary btn-sm"><Upload size={14} />{t('site.cvReplace')}</button>
                <button type="button" onClick={remove} disabled={busy === 'cv'} className="btn-secondary btn-sm !px-2.5 text-red-600" title={t('site.delete')} aria-label={t('site.delete')}><Trash2 size={14} /></button>
              </div>
            </div>
          ) : (
            <button type="button" onClick={() => fileRef.current?.click()} disabled={busy === 'cv'} className="btn-secondary btn-sm mt-2">
              {busy === 'cv' ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}{t('site.cvUpload')}
            </button>
          )}
          <input ref={fileRef} type="file" className="hidden" accept=".pdf,.doc,.docx,application/pdf,application/msword,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            onChange={(e) => upload(e.target.files?.[0])} />
        </div>
      </div>
    </section>
  );
}
