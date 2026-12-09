import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import AppShell, { Breadcrumbs } from '../../components/AppShell';
import { WorkplacePanel, ScreeningForm } from './RecruiterWorkplace';
import HistoryPanel from '../reports/HistoryPanel';
import { DecisionBadge, DecisionRows } from './Decision';
import { Requests } from './RecruiterHub';
import { fetchCandidateHistory, candidateFullPdf, downloadCandidateCv, saveBlob } from '../../api/portal';
import {
  User,
  Award,
  AlertCircle,
  ShieldCheck,
  BarChart2,
  FileText,
  TrendingUp,
  Linkedin,
  Download,
  Eye,
  Loader2,
} from 'lucide-react';

/** The candidate's own LinkedIn profile and latest CV (always the version they last uploaded). */
function ProfileLinks({ userId, linkedin, cv }) {
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const get = async (mode) => {
    setBusy(mode); setError('');
    try {
      const res = await downloadCandidateCv(userId);
      if (mode === 'view' && /pdf/i.test(res.data?.type || '')) {
        const url = URL.createObjectURL(res.data);
        window.open(url, '_blank', 'noopener');
        setTimeout(() => URL.revokeObjectURL(url), 60000);
      } else saveBlob(res, cv?.filename || 'candidate-cv');
    } catch { setError('The CV could not be opened. The candidate may have removed it.'); }
    setBusy('');
  };
  const pdf = /\.pdf$/i.test(cv?.filename || '');
  return (
    <div className="flex flex-col items-start gap-2 md:items-end">
      <div className="flex flex-wrap gap-2">
        {linkedin ? (
          <a href={linkedin} target="_blank" rel="noopener noreferrer nofollow" className="btn-secondary btn-sm"><Linkedin size={15} />LinkedIn profile</a>
        ) : <span className="btn-secondary btn-sm pointer-events-none opacity-60" title="The candidate has not added a LinkedIn profile"><Linkedin size={15} />No LinkedIn profile</span>}
        {cv ? (
          <>
            {pdf && <button onClick={() => get('view')} disabled={!!busy} className="btn-secondary btn-sm">{busy === 'view' ? <Loader2 size={15} className="animate-spin" /> : <Eye size={15} />}View CV</button>}
            <button onClick={() => get('download')} disabled={!!busy} className="btn-primary btn-sm">{busy === 'download' ? <Loader2 size={15} className="animate-spin" /> : <Download size={15} />}Download CV</button>
          </>
        ) : <span className="btn-secondary btn-sm pointer-events-none opacity-60"><FileText size={15} />No CV uploaded</span>}
      </div>
      {cv && <p className="text-xs text-slate-500">Latest CV: {cv.filename} · updated {new Date(cv.uploaded_at.endsWith('Z') ? cv.uploaded_at : `${cv.uploaded_at}Z`).toLocaleDateString()}</p>}
      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}
    </div>
  );
}

const PORTAL_SVC = import.meta.env?.VITE_PORTAL_SVC_URL || "http://localhost:5005";
const CRITERIA = { fluency_coherence: 'Fluency & coherence', lexical_resource: 'Vocabulary', grammar: 'Grammar' };

// Competency Formatter Helper
const formatCompetency = (score, pathway) => {
  const numScore = parseFloat(score) || 0;
  const pathwayUpper = (pathway || 'CEFR').toUpperCase();

  if (pathwayUpper.includes('IELTS')) {
    const band = numScore > 9 ? (numScore / 100) * 9 : numScore;
    const formattedBand = `Band ${band.toFixed(1)}`;

    // Fix (D09): levels follow the CEFR-IELTS alignment of thesis Table 3.4
    if (band >= 8.5) return { primary: formattedBand, badge: 'C2 • Expert', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
    if (band >= 7.0) return { primary: formattedBand, badge: 'C1 • Advanced', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
    if (band >= 5.5) return { primary: formattedBand, badge: 'B2 • Competent', color: 'bg-blue-50 text-blue-700 border-blue-200' };
    if (band >= 4.0) return { primary: formattedBand, badge: 'B1 • Limited', color: 'bg-amber-50 text-amber-700 border-amber-200' };
    if (band >= 3.0) return { primary: formattedBand, badge: 'A2 • Basic', color: 'bg-orange-50 text-orange-700 border-orange-200' };
    return { primary: formattedBand, badge: 'A1 • Beginner', color: 'bg-red-50 text-red-700 border-red-200' };
  }

  if (numScore >= 85) return { primary: 'Level C2', badge: 'Mastery', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  if (numScore >= 70) return { primary: 'Level C1', badge: 'Effective', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  if (numScore >= 55) return { primary: 'Level B2', badge: 'Vantage', color: 'bg-blue-50 text-blue-700 border-blue-200' };
  if (numScore >= 40) return { primary: 'Level B1', badge: 'Threshold', color: 'bg-amber-50 text-amber-700 border-amber-200' };
  if (numScore >= 20) return { primary: 'Level A2', badge: 'Basic', color: 'bg-red-50 text-red-700 border-red-200' };
  return { primary: 'Level A1', badge: 'Beginner', color: 'bg-red-50 text-red-700 border-red-200' };
};

export default function CandidateEvaluationView() {
  const { userId } = useParams();
  const [params, setParams] = useSearchParams();
  const role = params.get('role') || '';
  const competencies = params.get('competencies') || '';
  const category = params.get('category') || '';
  const navigate = useNavigate();
  const { token: authToken } = useAuth();
  const token = authToken;

  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const load = async () => {
      if (!userId) return;
      try {
        setLoading(true);
        // one call: level, criteria, progress, suitability for the role and the exploratory job model
        const res = await fetch(
          `${PORTAL_SVC}/api/portal/recruiter/candidate/${userId}/recommendations?role=${encodeURIComponent(role)}&competencies=${encodeURIComponent(competencies)}&category=${encodeURIComponent(category)}`,
          { headers: { 'Authorization': `Bearer ${token}` } });
        if (res.ok) {
          setData(await res.json());
        } else if (res.status === 402) {
          setError("You have used this month's candidate views. See Plans to upgrade to Recruiter Pro.");
        } else {
          setError('This candidate is not available. They may have stopped sharing their profile.');
        }
      } catch (err) {
        console.error('Error fetching candidate evaluation:', err);
        setError('Unable to load evaluation metrics. Please try again.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [userId, token, role, category]);

  if (loading) {
    return (
      <AppShell><div className="flex items-center justify-center p-16">
        <div className="text-gray-500 font-medium">Loading evaluation profile...</div>
      </div></AppShell>
    );
  }

  if (error || !data) {
    return (
      <AppShell>
        <div className="max-w-4xl mx-auto card p-8 text-center">
          <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-3" />
          <h2 className="text-base font-semibold text-gray-900">{error || 'Candidate record not found'}</h2>
          <button onClick={() => navigate('/portal')} className="btn-primary mt-4">Back to the recruiter portal</button>
        </div>
      </AppShell>
    );
  }

  const assessed = data.overall_score !== null && data.overall_score !== undefined;
  const { primary, badge, color } = assessed ? formatCompetency(data.overall_score, data.pathway)
    : { primary: 'Not assessed', badge: 'No data', color: 'bg-gray-50 text-gray-500 border-gray-200' };
  const fit = data.suitability;
  const upper = String(data.pathway).toUpperCase() === 'IELTS' ? 9 : 100;
  const gain = data.improvement_index;

  return (
    <AppShell>
      <div className="mx-auto max-w-6xl space-y-6">

        <div className="flex flex-wrap items-center justify-between gap-3">
          <Breadcrumbs items={[{ label: 'Recruiter portal', to: '/portal' }, { label: data.name || 'Candidate' }]} />
          <span className="badge-gray"><ShieldCheck size={13} />Shared by the candidate · read-only</span>
        </div>

        {/* Candidate header: who, the latest level, and the candidate's own LinkedIn profile and CV */}
        <div className="card p-6">
          <div className="flex flex-col justify-between gap-5 md:flex-row md:items-start">
            <div className="flex min-w-0 items-start gap-3">
              <span className="grid h-12 w-12 shrink-0 place-items-center rounded-lg border border-slate-200 bg-slate-50 text-slate-500"><User className="h-6 w-6" /></span>
              <div className="min-w-0">
                <h1 className="truncate text-xl font-semibold text-slate-900">{data.name || 'Candidate'}{data.username && <span className="ml-2 text-sm font-normal text-slate-500">@{data.username}</span>}</h1>
                <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm">
                  <div><dt className="inline text-slate-500">Pathway </dt><dd className="inline font-medium text-slate-900">{data.pathway || '—'}</dd></div>
                  <div><dt className="inline text-slate-500">Latest level </dt><dd className="inline font-medium text-slate-900">{primary}</dd></div>
                  {role && <div><dt className="inline text-slate-500">Role </dt><dd className="inline font-medium text-slate-900">{role}</dd></div>}
                </dl>
              </div>
            </div>
            <ProfileLinks userId={userId} linkedin={data.linkedin_url} cv={data.cv} />
          </div>
        </div>

        {/* The English decision for this role: meets / borderline / below, with its uncertainty (not a rank) */}
        {data.decision && (
          <div className="card p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-gray-900">English requirement{role ? ` · ${role}` : ''}</h2>
              <DecisionBadge status={data.decision.overall} size="lg" />
            </div>
            <div className="mt-4"><DecisionRows decision={data.decision} /></div>
            <div className="mt-4 border-t border-slate-100 pt-4">
              <Requests candidateId={userId} invitations={data.invitations} contact={data.contact}
                canContact={data.recruiter?.can_contact} onDone={() => window.location.reload()} />
              {!data.reports_allowed && <p className="mt-2 text-xs text-slate-500">The candidate's full session reports open when they accept your request (or share them with all recruiters).</p>}
            </div>
          </div>
        )}

        {/* Competency & Status Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="card p-5 flex items-center justify-between">
            <div>
              <span className="text-xs font-semibold text-gray-500 block">PROFICIENCY LEVEL</span>
              <span className={`inline-block mt-2 px-3 py-1 rounded-lg text-sm font-bold border ${color}`}>{badge}</span>
              {assessed && <span className="block text-xs text-gray-500 mt-2">{data.overall_score} / {upper} · {data.pathway} scale</span>}
            </div>
            <Award className="w-8 h-8 text-slate-300" />
          </div>

          <div className="card p-5 flex items-center justify-between" title={fit?.method}>
            <div>
              <span className="text-xs font-semibold text-gray-500 block" title="Thesis Eq. 3.8, shown for reference; the decision above is what to act on">SUITABILITY (REFERENCE){role ? ` · ${role}` : ''}</span>
              {fit ? (
                <>
                  <span className="text-xl font-bold text-gray-900 mt-1 block">{fit.score} / 100</span>
                  <span className="text-xs text-gray-500">{fit.verdict}: band {fit.candidate_band} ({fit.candidate_level}) vs required {fit.required_band} ({fit.required_level}){fit.band_gap > 0 ? `, gap ${fit.band_gap}` : ''}</span>
                </>
              ) : <span className="text-sm text-gray-400 mt-1 block">Not available</span>}
            </div>
            <FileText className="w-8 h-8 text-slate-300" />
          </div>

          <div className="card p-5 flex items-center justify-between">
            <div>
              <span className="text-xs font-semibold text-gray-500 block">PROGRESS</span>
              {gain ? (
                <>
                  <span className={`text-xl font-bold mt-1 block ${gain.value >= 0 ? 'text-green-700' : 'text-red-700'}`}>
                    {gain.value >= 0 ? '+' : ''}{Math.round(gain.value * 100)}%
                  </span>
                  <span className="text-xs text-gray-500">{gain.first} → {gain.latest} over {gain.sessions} assessments</span>
                </>
              ) : <span className="text-sm text-gray-400 mt-1 block">Needs three assessments</span>}
            </div>
            <TrendingUp className="w-8 h-8 text-slate-300" />
          </div>
        </div>

        {/* Criterion profile */}
        {data.criteria && (
          <div className="card p-6">
            <h2 className="text-base font-semibold text-gray-900 flex items-center mb-4">
              <BarChart2 className="w-4 h-4 mr-2 text-slate-500" /> Criterion profile (recent assessments)
            </h2>
            <div className="space-y-3">
              {Object.entries(CRITERIA).map(([k, label]) => (
                <div key={k}>
                  <div className="flex justify-between text-xs mb-1"><span className="text-gray-600">{label}</span><span className="font-bold">{data.criteria[k] ?? '—'}</span></div>
                  <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className="h-2 bg-brand-600" style={{ width: `${((data.criteria[k] || 0) / upper) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
            <p className="text-xs text-gray-500 mt-3">Assessed against the published CEFR and IELTS Speaking descriptors. Pronunciation is assessed separately (accent-tolerant, focused on intelligibility) and is not part of these three criteria.</p>
          </div>
        )}

        {/* Every session from the first one: charts, scores, and the full session reports when the candidate shares them */}
        <HistoryPanel load={() => fetchCandidateHistory(userId)} fullPdf={(track) => candidateFullPdf(userId, track)}
          hrefFor={(r) => `/recruiter/candidate/${userId}/report/${r.session_id}`} filename="candidate-progress.pdf" />

        {/* Purpose layer: workplace / interview evidence per CEFR workplace scale, and a role-specific screening task */}
        <div className="grid lg:grid-cols-2 gap-6 items-start">
          <WorkplacePanel profile={data.workplace_profile} match={data.competency_match} />
          <ScreeningForm candidateId={userId} role={role} requiredLevel={data.required_level}
            competencies={competencies ? competencies.split(',').filter(Boolean) : []} />
        </div>

        {/* Role fit: the three English-intensive roles (and seniority) this candidate's measured English fits best,
            from the trained model (ml/job_matching); within the category of the recruiter's role when it is known */}
        <div className="card p-6">
          <div className="mb-1 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-gray-900">
                Roles this candidate's spoken English fits{data.role_category ? ` · ${data.role_category}` : ''}
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">The same roles, in the same order, that the candidate sees on their own dashboard{data.candidate_category ? ` (they follow ${data.candidate_category})` : ''}.</p>
            </div>
            <select aria-label="Job category" className="input !w-auto" value={category || data.role_category_id || ''}
              onChange={(e) => { const next = new URLSearchParams(params); if (e.target.value) next.set('category', e.target.value); else next.delete('category'); setParams(next, { replace: true }); }}>
              <option value="">All categories</option>
              {(data.categories || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          {data.candidate_goal && (
            <p className="mb-3 mt-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
              Candidate's own goal: <span className="font-semibold text-slate-900">{data.candidate_goal.title}</span> ({data.candidate_goal.role_title}, CEFR {data.candidate_goal.level})
              {data.candidate_goal.status && <span className={`ml-2 ${data.candidate_goal.status === 'ready' || data.candidate_goal.status === 'above' ? 'badge-green' : 'badge-amber'}`}>{data.candidate_goal.status === 'ready' || data.candidate_goal.status === 'above' ? 'Fits now' : 'Working towards it'}</span>}
            </p>
          )}
          <p className="text-xs text-gray-500 mb-4">{data.model_note}</p>
          {(data.top_recommendations || []).length === 0 ? (
            <p className="text-sm text-gray-500">No suggestion yet.</p>
          ) : (
            <ol className="grid gap-3 sm:grid-cols-3">
              {data.top_recommendations.map((rec, index) => (
                <li key={`${rec.role}-${rec.tier}`} className="rounded-xl border border-gray-200 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide text-gray-400">#{index + 1} · {rec.tier_name}</span>
                    <span className="badge-brand shrink-0">CEFR {rec.level}</span>
                  </div>
                  <p className="mt-1 text-[15px] font-semibold leading-snug text-gray-900">{rec.title}</p>
                  <p className="text-xs text-gray-500">{rec.role_title} · {rec.category_name}</p>
                  <div className="mt-3 flex items-center gap-2">
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-100" role="img" aria-label={`Fit probability ${Math.round(rec.fit * 100)}%`}>
                      <div className="h-full rounded-full bg-brand-600" style={{ width: `${Math.round(rec.fit * 100)}%` }} />
                    </div>
                    <span className="text-sm font-semibold text-gray-800">{Math.round(rec.fit * 100)}%</span>
                  </div>
                  <p className="mt-1 text-[11px] text-gray-400">estimated probability that the candidate's English fits this tier</p>
                </li>
              ))}
            </ol>
          )}
          {data.job_model?.kind === 'model' && (
            <p className="mt-3 text-[11px] text-gray-400">
              Model {data.job_model.version} ({String(data.job_model.algorithm || '').replace('_', ' ')}) · test F1 {data.job_model.metrics?.f1} · ROC-AUC {data.job_model.metrics?.roc_auc} · evidence: ml/job_matching/README.md
            </p>
          )}
        </div>

        <div className="card p-6 space-y-4">
          <h2 className="text-base font-semibold text-gray-900 flex items-center">
            <AlertCircle className="w-4 h-4 mr-2 text-slate-500" />
            Main area to improve
          </h2>
          <div className="p-4 bg-gray-50 rounded-xl border border-gray-200 text-sm text-gray-700 leading-relaxed">
            {fit?.weakest_criterion ? `Weakest criterion: ${CRITERIA[fit.weakest_criterion] || fit.weakest_criterion}. ` : ''}
            Levels are assessed against the published CEFR and IELTS Speaking descriptors, and the candidate can ask a teacher to review any result.
          </div>
        </div>

      </div>
    </AppShell>
  );
}
