import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { ShieldCheck, Briefcase, Mic, Loader2 } from 'lucide-react';
import { fetchPublicProfile } from '../../api/portal';
import { useI18n } from '../../i18n';
import { Logo, LanguageSwitcher } from '../../components/Brand';
import { CompetencyList } from '../learner/PurposeCards';
import HistoryPanel from '../reports/HistoryPanel';
import { fetchPublicHistory, publicFullPdf } from '../../api/portal';

const DELIVERY_STYLE = { good: 'bg-emerald-50 text-emerald-700', developing: 'bg-amber-50 text-amber-700', focus: 'bg-red-50 text-red-700' };
const CATEGORY = { 'School Student': 'auth.roleSchool', 'University Student': 'auth.roleUniversity', 'Working Professional': 'auth.roleProfessional' };

// A learner's shared speaking profile: opened from their link (CV, LinkedIn), no sign-in
export default function PublicProfile() {
  const { token } = useParams();
  const { t } = useI18n();
  const [data, setData] = useState(null);
  const [state, setState] = useState('loading');

  useEffect(() => {
    fetchPublicProfile(token).then((r) => { setData(r.data); setState('ok'); }).catch(() => setState('missing'));
  }, [token]);

  const ielts = String(data?.pathway || '').toUpperCase() === 'IELTS';
  const scoreLine = (s) => (s === null || s === undefined ? '' : ielts ? t('pub.ielts', { band: Number(s).toFixed(1) }) : t('pub.cefr', { score: s }));
  const date = (d) => (d ? new Date(d).toLocaleDateString() : '');

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4"><Logo to="/" /><LanguageSwitcher compact /></div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-10">
        {state === 'loading' && <div className="grid place-items-center py-24"><Loader2 className="animate-spin text-brand-600" size={40} /></div>}
        {state === 'missing' && <div className="card p-10 text-center text-slate-600">{t('pub.notActive')}</div>}
        {state === 'ok' && data && (
          <div className="space-y-6">
            <div className="card overflow-hidden">
              <div className="bg-brand-gradient p-6 text-white">
                <div className="flex items-center gap-2 text-sm font-medium text-brand-100"><ShieldCheck size={17} />{t('pub.title')}</div>
                <h1 className="mt-2 text-3xl font-extrabold">{data.name}</h1>
                <p className="mt-1 text-sm text-brand-100">{[t(CATEGORY[data.category] || data.category || ''), data.country].filter(Boolean).join(' · ')}</p>
                {data.share?.purpose === 'application' && (
                  <p className="mt-2 inline-block rounded-lg bg-white/15 px-3 py-1 text-xs">
                    {t('pub.sharedFor', { org: data.share.audience || '' })}{data.share.expires_at ? ` · ${t('shares.until', { date: new Date(data.share.expires_at).toLocaleDateString() })}` : ''}
                  </p>
                )}
              </div>
              <div className="grid sm:grid-cols-2 gap-4 p-6">
                <div className="rounded-xl bg-slate-50 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400"><Mic size={14} />{t('pub.general')}</div>
                  {data.general ? (
                    <>
                      <div className="mt-2 flex items-center gap-2 text-2xl font-extrabold text-slate-900">CEFR {data.general.level}</div>
                      <div className="mt-1 text-sm text-slate-600">{scoreLine(data.general.score)}</div>
                      <div className="mt-2 text-xs text-slate-500">{t('pub.assessments', { n: data.general.sessions })} · {t('pub.last', { date: date(data.general.last_assessed) })}</div>
                      {data.general.spread !== null && data.general.spread !== undefined && <div className="text-xs text-slate-500">{t('pub.spread', { v: data.general.spread })}</div>}
                      {data.general.criteria && (
                        <ul className="mt-3 space-y-1 text-xs text-slate-600">
                          {Object.entries(data.general.criteria).map(([k, v]) => <li key={k} className="flex justify-between"><span>{t(`crit.${k}`)}</span><span className="font-semibold">{v}</span></li>)}
                        </ul>
                      )}
                    </>
                  ) : <div className="mt-2 text-sm text-slate-400">{t('pub.notAssessed')}</div>}
                </div>
                <div className="rounded-xl bg-sky-50 p-4">
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-700"><Briefcase size={14} />{t('pub.workplace')}</div>
                  {data.workplace ? (
                    <>
                      <div className="mt-2 flex items-center gap-2 text-2xl font-extrabold text-slate-900">CEFR {data.workplace.level}</div>
                      <div className="mt-1 text-sm text-slate-600">{scoreLine(data.workplace.score)}</div>
                      <div className="mt-2 text-xs text-slate-500">{t('pub.assessments', { n: data.workplace.sessions })} · {t('pub.last', { date: date(data.workplace.last_assessed) })}</div>
                    </>
                  ) : <div className="mt-2 text-sm text-slate-400">{t('pub.notAssessed')}</div>}
                </div>
              </div>
              {data.competencies?.length > 0 && (
                <div className="border-t border-slate-100 p-6">
                  <h2 className="mb-3 text-sm font-bold text-slate-900">{t('pub.scales')}</h2>
                  <CompetencyList items={data.competencies} pathway={data.pathway} />
                  {data.delivery?.length > 0 && (
                    <div className="mt-4">
                      <div className="mb-2 text-xs text-slate-500">{t('pub.delivery')}</div>
                      <div className="flex flex-wrap gap-1.5">
                        {data.delivery.map((d) => <span key={d.name} className={`rounded-md px-2 py-0.5 text-xs font-medium ${DELIVERY_STYLE[d.status] || ''}`}>{t(`coach.dim.${d.name}`)}</span>)}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
            <HistoryPanel load={() => fetchPublicHistory(token)} fullPdf={(track) => publicFullPdf(token, track)}
              hrefFor={(r) => `/p/${token}/report/${r.session_id}`} filename="linguify-speaking-progress.pdf" />
            <p className="text-xs leading-relaxed text-slate-500" lang="en">{data.statement}</p>
            <p className="text-xs text-slate-400">{t('pub.generated', { date: date(data.generated_at) })}</p>
          </div>
        )}
      </main>
    </div>
  );
}
