import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarCheck, PlayCircle, AlertCircle, Users, Mail, Mic, Briefcase } from 'lucide-react';
import { fetchDashboardData, fetchRoadmap, fullReportPdf } from '../../api/learning';
import { useAuth } from '../../context/AuthContext';
import { useI18n } from '../../i18n';
import AppShell, { PageHeader } from '../../components/AppShell';
import { JoinClassDialog } from './MyClasses';
import PlanCard from '../billing/PlanCard';
import { CardTitle, Milestones, PrivacyCard, TeacherReplies, fmtScore } from './LearnerInsights';
import JobMatches from './JobMatches';
import LevelPath from './LevelPath';
import { GoalCard, WorkplaceCard, ScreeningInvites } from './PurposeCards';
import { SharesCard, CredentialsCard, RecruiterRequests, Opportunities } from './EvidenceSharing';
import { SKIP_KEY } from './GoalSetup';
import { ScoreHistoryChart, CriterionChart, isIelts } from '../reports/ProgressCharts';
import SessionList from '../reports/SessionList';
import { TrackTabs } from '../reports/HistoryPanel';
import Photo from '../../components/Photo';
import { IMAGES } from '../../assets/images';
import CareerProfile from './CareerProfile';
import { PdfButton } from '../reports/download';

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

/** Thesis Eq. 3.9 (normalised gain) needs three assessments; until then the tile says how many are done. */
function ImprovementStat({ ii, sessions }) {
  const { t } = useI18n();
  const done = Math.min(3, sessions);
  return (
    <div className="stat" title={t('dash.improvementHelp')}>
      <div className="stat-label">{t('dash.improvementIndex')}</div>
      {ii ? (
        <div className={`stat-value ${ii.value >= 0 ? 'text-emerald-700' : 'text-red-700'}`}>{ii.value >= 0 ? '+' : ''}{Math.round(ii.value * 100)}%</div>
      ) : (
        <>
          <div className="mt-2 flex items-center gap-1.5" aria-hidden="true">
            {[0, 1, 2].map((i) => <span key={i} className={`h-1.5 flex-1 rounded-full ${i < done ? 'bg-brand-600' : 'bg-slate-200'}`} />)}
          </div>
          <div className="mt-2 text-sm font-medium text-slate-700">{t('dash.improvementSoon', { n: done })}</div>
        </>
      )}
    </div>
  );
}

/** A titled group of cards (overview, progress, career, ...): keeps every dashboard in the same order and rhythm. */
function Section({ id, title, children, right }) {
  return (
    <section id={id} className="scroll-mt-24 space-y-3">
      <div className="section-head"><h2>{title}</h2>{right}</div>
      {children}
    </section>
  );
}

export default function Dashboard() {
  const { t } = useI18n();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState({ latest_overall_score: 0, history: [], tracks: {} });
  const [roadmap, setRoadmap] = useState([]);
  const [loading, setLoading] = useState(true);
  const [joinOpen, setJoinOpen] = useState(false);
  const [track, setTrack] = useState(null);

  // each track (general speaking, workplace and interview) has its own level, charts and sessions; a learner who
  // has taken only one of them sees that one, so a workplace-only learner gets the full dashboard too
  const tracks = data.tracks || {};
  const shownTrack = tracks[track] ? track : (data.default_track && tracks[data.default_track] ? data.default_track : Object.keys(tracks)[0]);
  const block = tracks[shownTrack];
  const pathway = block?.pathway || data.pathway || user?.pathway || 'CEFR';
  const isIELTS = isIelts(pathway);
  const hasHistory = Boolean(block);
  const history = block?.history || [];

  // the learner sets a goal before the dashboard (once; "Later" skips it for this browser session)
  useEffect(() => {
    let skipped = false;
    try { skipped = sessionStorage.getItem(SKIP_KEY) === '1'; } catch { /* storage may be blocked */ }
    if (user && !user.goal_set_at && !skipped) navigate('/goal', { replace: true });
  }, [user]);

  useEffect(() => {
    Promise.all([fetchDashboardData(), fetchRoadmap()])
      .then(([stats, road]) => { setData(stats.data || { history: [] }); setRoadmap(road.data?.tasks || []); })
      .catch((err) => console.error('Dashboard load failed', err))
      .finally(() => setLoading(false));
  }, []);

  const { primary, level } = formatCompetency(block?.current_level_score ?? 0, pathway);
  const firstName = (user?.full_name || '').split(' ')[0];

  const adult = user?.role === 'University Student' || user?.role === 'Working Professional';
  const latest = history[history.length - 1];

  return (
    <AppShell>
      <PageHeader
        title={firstName ? t('dash.welcomeName', { name: firstName }) : t('dash.welcome')}
        subtitle={t('dash.subtitle')}
        actions={<>
          <button onClick={() => setJoinOpen(true)} className="btn-secondary"><Users size={16} />{t('dash.joinClass')}</button>
          <button onClick={() => navigate('/classes?tab=messages')} className="btn-secondary"><Mail size={16} />{t('dash.contactTeacher')}</button>
          {data.workplace?.available && (
            <button onClick={() => navigate('/speaking-room?track=workplace')} className="btn-secondary"><Briefcase size={16} />{t('wps.badge')}</button>
          )}
          <button onClick={() => navigate('/speaking-room')} className="btn-primary"><PlayCircle size={17} />{t('dash.start')}</button>
        </>}
      />

      <div className="mb-8"><PlanCard /></div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="card h-28 animate-pulse bg-slate-100" />)}</div>
      ) : !hasHistory ? (
        <div className="card grid items-stretch overflow-hidden md:grid-cols-[1.2fr_1fr]">
          <div className="self-center p-8 sm:p-10">
            <h2 className="text-2xl font-bold text-slate-900">{t('dash.emptyTitle')}</h2>
            <p className="mt-2 max-w-xl leading-relaxed text-slate-600">{t('dash.emptyText')}</p>
            <button onClick={() => navigate('/speaking-room')} className="btn-primary btn-lg mt-6"><Mic size={18} />{t('dash.start')}</button>
          </div>
          <div className="relative hidden min-h-[16rem] md:block"><Photo img={IMAGES.emptyDashboard} className="absolute inset-0" /></div>
        </div>
      ) : (
        <div className="space-y-10">
          {/* 1. where the learner stands */}
          <Section title={t('site.secOverview')} right={
            <div className="flex flex-wrap items-center gap-2">
              <TrackTabs tracks={tracks} value={shownTrack} onChange={setTrack} />
              <PdfButton make={() => fullReportPdf(shownTrack)} filename={`linguify-progress-${shownTrack}.pdf`} label={t('rep.downloadFull')} />
            </div>
          }>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div className="stat border-l-4 border-l-brand-600">
                <div className="stat-label">{t(shownTrack === 'workplace' ? 'rep.workplaceLevel' : 'dash.currentLevel')}</div>
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-3xl font-bold tracking-tight text-slate-900">{primary}</span>
                  <span className="badge-brand">CEFR {block.current_level || level}</span>
                </div>
                <div className="mt-1 text-xs text-slate-500">{t('dash.estimateFrom', { n: Math.min(3, history.length), pathway })}</div>
              </div>
              <div className="stat">
                <div className="stat-label">{t('dash.assessments')}</div>
                <div className="stat-value">{history.length}</div>
                <div className="mt-1 text-xs text-slate-500">{latest?.date ? t('site.lastOn', { date: latest.date }) : ''}</div>
              </div>
              <div className="stat">
                <div className="stat-label">{t('dash.latest')}</div>
                <div className="stat-value">{fmtScore(block.latest_overall_score, pathway)}</div>
                <div className="mt-1 text-xs text-slate-500">{isIELTS ? t('site.bandScale') : t('site.scoreScale')}</div>
              </div>
              <ImprovementStat ii={block.improvement_index} sessions={history.length} />
            </div>
          </Section>

          {/* 2. progress and what to practise */}
          <Section id="progress" title={t('site.secProgress')}>
            <div className="grid gap-6 lg:grid-cols-3 [&>*]:h-full">
              <div className="lg:col-span-2"><ScoreHistoryChart block={block} /></div>
              <div className="card card-pad">
                <CardTitle icon={CalendarCheck}>{t('dash.roadmap')}</CardTitle>
                {roadmap.length ? (
                  <ol className="space-y-2">
                    {roadmap.map((task, i) => (
                      <li key={i} className="flex gap-3 rounded-lg border border-slate-200 p-3">
                        <span className="grid h-6 w-6 shrink-0 place-items-center rounded-md bg-slate-100 text-xs font-semibold text-slate-700">{i + 1}</span>
                        <span className="text-sm leading-relaxed text-slate-700">{task}</span>
                      </li>
                    ))}
                  </ol>
                ) : <p className="text-sm text-slate-500">{t('dash.roadmapEmpty')}</p>}
              </div>
              <div className="lg:col-span-2"><CriterionChart block={block} /></div>
              <div className="card card-pad">
                <CardTitle icon={AlertCircle}>{t('dash.weaknesses')}</CardTitle>
                <ul className="divide-y divide-slate-100">
                  {history.slice().reverse().slice(0, 4).map((s) => (
                    <li key={s.session_id} className="flex items-start justify-between gap-3 py-2.5 first:pt-0">
                      <div className="min-w-0">
                        <div className="text-xs font-medium text-slate-400">{s.date}</div>
                        <div className="mt-1 flex flex-wrap gap-1.5">{[...new Set(s.weaknesses || [])].map((w, i) => <span key={i} className="badge-gray">{w}</span>)}</div>
                      </div>
                      <span className="shrink-0 text-sm font-semibold text-slate-700">{isIELTS ? `Band ${fmtScore(s.score, pathway)}` : s.score}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </Section>

          {/* 3. every assessment, the goal and the level path */}
          <Section title={t('site.secRecords')}>
            <div className="grid gap-6 lg:grid-cols-3 [&>*]:h-full">
              <div className="lg:col-span-2">
                <SessionList block={block} hrefFor={(r) => `/report/${r.session_id}`}
                  note={t('rep.listOwn', { n: history.length, years: Math.round((data.report_window_days || 730) / 365), max: data.pdf_max_sessions || 12 })} />
              </div>
              <div className="[&>*]:h-full"><GoalCard goal={data.goal} pathway={pathway} /></div>
            </div>
            <div className="mt-6"><LevelPath key={shownTrack} track={shownTrack} /></div>
          </Section>

          {/* 4. careers (adults): roles the English fits, workplace speaking, recruiters */}
          {adult && (
            <Section id="career" title={t('site.secCareer')}>
              <div id="screening" className="grid scroll-mt-24 items-start gap-6 lg:grid-cols-2 empty:hidden">
                <ScreeningInvites />
                <RecruiterRequests />
              </div>
              <JobMatches />
              <div className="grid items-start gap-6 lg:grid-cols-2">
                <WorkplaceCard workplace={data.workplace} />
                <Opportunities />
              </div>
            </Section>
          )}

          {/* 5. what others may see: profile link, LinkedIn, CV, privacy, application links, credentials */}
          {adult && (
            <Section id="profile" title={t('site.secProfile')}>
              <div className="grid items-start gap-6 lg:grid-cols-2">
                <CareerProfile level={block.current_level || level} />
                <div className="space-y-6"><PrivacyCard /><SharesCard /><CredentialsCard hasHistory /></div>
              </div>
            </Section>
          )}

          {/* 6. classes and milestones */}
          <Section id="classes" title={t('site.secClasses')}>
            <div className="grid items-start gap-6 lg:grid-cols-2">
              <TeacherReplies />
              <Milestones items={data.achievements} />
            </div>
            {!adult && <PrivacyCard />}
          </Section>
        </div>
      )}

      {/* before the first assessment: goal, classes and (adults) the profile are already available */}
      {!loading && !hasHistory && (
        <div className="mt-8 grid items-start gap-6 lg:grid-cols-2">
          <GoalCard goal={data.goal} pathway={pathway} />
          <TeacherReplies />
          <RecruiterRequests />
          <div id="screening" className="scroll-mt-24 empty:hidden"><ScreeningInvites /></div>
          {adult && <WorkplaceCard workplace={data.workplace} />}
          {adult && <CareerProfile />}
          <PrivacyCard />
        </div>
      )}

      <JoinClassDialog open={joinOpen} onClose={() => setJoinOpen(false)} onJoined={() => navigate('/classes')} />
    </AppShell>
  );
}
