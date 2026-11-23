import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { CalendarCheck, TrendingUp, Award, PlayCircle, AlertCircle, Users, KeyRound, X, CheckCircle2, Mail, Mic } from 'lucide-react';
import { fetchDashboardData, fetchRoadmap } from '../../api/learning';
import { joinClass } from '../../api/auth';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import AppShell, { PageHeader } from '../../components/AppShell';
import ContactTeacherModal from '../portal/ContactTeacherModal';
import PlanCard from '../billing/PlanCard';
import { CardTitle, CriterionProgress, Milestones, ScoreRecords, PrivacyCard, TeacherReplies, fmtScore } from './LearnerInsights';

// Level badge following the CEFR–IELTS alignment of thesis Table 3.4 (Fix D09)
export const formatCompetency = (score, pathway) => {
  const n = parseFloat(score) || 0;
  if ((pathway || 'CEFR').toUpperCase().includes('IELTS')) {
    const band = n > 9 ? (n / 100) * 9 : n;
    const level = band >= 8.5 ? 'C2' : band >= 7 ? 'C1' : band >= 5.5 ? 'B2' : band >= 4 ? 'B1' : band >= 3 ? 'A2' : 'A1';
    return { primary: `Band ${band.toFixed(1)}`, level };
  }
  const level = n >= 85 ? 'C2' : n >= 70 ? 'C1' : n >= 55 ? 'B2' : n >= 40 ? 'B1' : n >= 20 ? 'A2' : 'A1';
  return { primary: `${n}`, level };
};

function JoinClassModal({ onClose }) {
  const { t } = useI18n();
  const [code, setCode] = useState('');
  const [state, setState] = useState({ loading: false, error: null, success: null });
  const submit = async (e) => {
    e.preventDefault();
    setState({ loading: true, error: null, success: null });
    try {
      const res = await joinClass(code.trim());
      setState({ loading: false, error: null, success: res.data.message });
      setTimeout(onClose, 1800);
    } catch (err) {
      setState({ loading: false, error: err.response?.data?.error || 'Could not join the class.', success: null });
    }
  };
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 backdrop-blur-sm p-4" role="dialog" aria-modal="true">
      <div className="card w-full max-w-md p-6 relative">
        <button onClick={onClose} className="btn-ghost !p-2 absolute right-3 top-3" aria-label={t('common.close')}><X size={18} /></button>
        <div className="flex items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-xl bg-brand-50 text-brand-600"><KeyRound size={22} /></span>
          <div>
            <h3 className="text-lg font-bold text-slate-900">{t('dash.joinTitle')}</h3>
            <p className="text-sm text-slate-500">{t('dash.joinText')}</p>
          </div>
        </div>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <label className="label" htmlFor="code">{t('dash.joinCode')}</label>
          <input id="code" maxLength={10} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} required
            className="input text-center font-mono text-xl tracking-[0.3em] uppercase" placeholder="ABC123" />
          {state.error && <p className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{state.error}</p>}
          {state.success && <p className="flex items-center gap-2 rounded-lg bg-emerald-50 p-2.5 text-sm text-emerald-700"><CheckCircle2 size={16} />{state.success}</p>}
          <button disabled={state.loading || !code.trim()} className="btn-primary w-full">{state.loading ? t('dash.joining') : t('dash.joinButton')}</button>
        </form>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { t } = useI18n();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState({ latest_overall_score: 0, history: [] });
  const [roadmap, setRoadmap] = useState([]);
  const [loading, setLoading] = useState(true);
  const [joinOpen, setJoinOpen] = useState(false);
  const [contactOpen, setContactOpen] = useState(false);

  const pathway = data.pathway || user?.pathway || 'CEFR';
  const isIELTS = pathway.toUpperCase().includes('IELTS');
  const hasHistory = (data.history || []).length > 0;

  useEffect(() => {
    Promise.all([fetchDashboardData(), fetchRoadmap()])
      .then(([stats, road]) => { setData(stats.data || { history: [] }); setRoadmap(road.data?.tasks || []); })
      .catch((err) => console.error('Dashboard load failed', err))
      .finally(() => setLoading(false));
  }, []);

  const { primary, level } = formatCompetency(data.current_level_score ?? data.latest_overall_score, pathway);
  const firstName = (user?.full_name || '').split(' ')[0];

  return (
    <AppShell>
      <PageHeader
        title={firstName ? t('dash.welcomeName', { name: firstName }) : t('dash.welcome')}
        subtitle={t('dash.subtitle')}
        actions={<>
          <button onClick={() => setJoinOpen(true)} className="btn-secondary"><Users size={17} />{t('dash.joinClass')}</button>
          <button onClick={() => setContactOpen(true)} className="btn-secondary"><Mail size={17} />{t('dash.contactTeacher')}</button>
          <button onClick={() => navigate('/speaking-room')} className="btn-primary"><PlayCircle size={18} />{t('dash.start')}</button>
        </>}
      />

      <div className="mb-8"><PlanCard light /></div>

      {loading ? (
        <div className="grid lg:grid-cols-3 gap-6">{[0, 1, 2].map((i) => <div key={i} className="card h-48 animate-pulse bg-slate-100" />)}</div>
      ) : !hasHistory ? (
        <div className="card overflow-hidden">
          <div className="grid md:grid-cols-[1fr_auto] items-center gap-6 p-8 sm:p-10 bg-gradient-to-r from-brand-50 to-white">
            <div>
              <h2 className="text-2xl font-extrabold text-slate-900">{t('dash.emptyTitle')}</h2>
              <p className="mt-2 max-w-xl text-slate-600">{t('dash.emptyText')}</p>
              <button onClick={() => navigate('/speaking-room')} className="btn-primary btn-lg mt-6"><Mic size={18} />{t('dash.start')}</button>
            </div>
            <div className="hidden md:grid h-32 w-32 place-items-center rounded-3xl bg-brand-gradient text-white shadow-lift"><Mic size={56} /></div>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="rounded-2xl bg-brand-gradient p-6 text-white shadow-lift flex flex-col justify-between">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-sm font-medium text-brand-100">{t('dash.currentLevel')}</p>
                  <p className="mt-2 text-5xl font-extrabold">{primary}</p>
                  <span className="mt-3 inline-block rounded-lg bg-white/15 px-3 py-1 text-sm font-bold">CEFR {level}</span>
                </div>
                <Award size={44} className="text-white/30" />
              </div>
              <div className="mt-6 grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-white/10 p-3"><div className="text-2xl font-bold">{data.history.length}</div><div className="text-xs text-brand-100">{t('dash.assessments')}</div></div>
                <div className="rounded-xl bg-white/10 p-3"><div className="text-2xl font-bold">{data.improvement_index ? `${data.improvement_index.value >= 0 ? '+' : ''}${Math.round(data.improvement_index.value * 100)}%` : '—'}</div><div className="text-xs text-brand-100">{t('dash.improvementIndex')}</div></div>
              </div>
              <p className="mt-6 border-t border-white/15 pt-4 text-xs text-brand-100 leading-relaxed">
                {t('dash.estimateFrom', { n: Math.min(3, data.history.length), pathway })} {t('dash.latest')}: {fmtScore(data.latest_overall_score, pathway)}.
              </p>
            </div>

            <div className="card card-pad lg:col-span-2">
              <CardTitle icon={TrendingUp} right={<span className="text-xs text-slate-400">{t('dash.scale')}: {isIELTS ? '0–9' : '0–100'}</span>}>
                {t('dash.scoreHistory')}
              </CardTitle>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.history} margin={{ left: -20, right: 8 }}>
                    <CartesianGrid stroke="#f1f5f9" vertical={false} />
                    <XAxis dataKey="date" stroke="#94a3b8" fontSize={12} />
                    <YAxis domain={isIELTS ? [0, 9] : [0, 100]} stroke="#94a3b8" fontSize={12} />
                    <Tooltip contentStyle={{ borderRadius: 12, borderColor: '#e2e8f0' }} />
                    <Line type="monotone" dataKey="score" stroke="#4f46e5" strokeWidth={3} dot={{ r: 4, fill: '#4f46e5' }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2"><CriterionProgress data={data} isIELTS={isIELTS} /></div>
            <div className="card card-pad">
              <CardTitle icon={CalendarCheck} color="text-violet-600">{t('dash.roadmap')}</CardTitle>
              {roadmap.length ? (
                <ol className="space-y-2.5">
                  {roadmap.map((task, i) => (
                    <li key={i} className="flex gap-3 rounded-xl bg-slate-50 p-3">
                      <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-violet-100 text-xs font-bold text-violet-700">{i + 1}</span>
                      <span className="text-sm text-slate-700 leading-relaxed">{task}</span>
                    </li>
                  ))}
                </ol>
              ) : <p className="text-sm text-slate-500">{t('dash.roadmapEmpty')}</p>}
            </div>
          </div>

          <div className="grid lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 space-y-6">
              <ScoreRecords history={data.history} pathway={pathway} />
              <div className="card card-pad">
                <CardTitle icon={AlertCircle} color="text-amber-500">{t('dash.weaknesses')}</CardTitle>
                <div className="space-y-2">
                  {data.history.slice().reverse().slice(0, 5).map((s) => (
                    <div key={s.session_id} className="flex items-start justify-between gap-4 rounded-xl border border-slate-100 p-3">
                      <div>
                        <div className="text-xs font-semibold text-slate-400">{s.date}</div>
                        <div className="mt-1 flex flex-wrap gap-1.5">{(s.weaknesses || []).map((w, i) => <span key={i} className="badge-gray">{w}</span>)}</div>
                      </div>
                      <span className="badge-brand shrink-0">{isIELTS ? `Band ${fmtScore(s.score, pathway)}` : s.score}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
            <div className="space-y-6">
              <Milestones items={data.achievements} />
              <PrivacyCard />
              <TeacherReplies />
            </div>
          </div>
        </div>
      )}

      {/* privacy setting is available even before the first assessment */}
      {!loading && !hasHistory && <div className="mt-6 grid lg:grid-cols-3 gap-6"><PrivacyCard /><TeacherReplies /></div>}

      {joinOpen && <JoinClassModal onClose={() => setJoinOpen(false)} />}
      <ContactTeacherModal isOpen={contactOpen} onClose={() => setContactOpen(false)} />
    </AppShell>
  );
}
