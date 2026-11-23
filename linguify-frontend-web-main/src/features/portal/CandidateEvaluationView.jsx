import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import AppShell from '../../components/AppShell';
import {
  ArrowLeft,
  User,
  Award,
  AlertCircle,
  ShieldCheck,
  BarChart2,
  FileText,
  TrendingUp
} from 'lucide-react';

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
  const [params] = useSearchParams();
  const role = params.get('role') || '';
  const navigate = useNavigate();
  const { token: authToken } = useAuth();
  const token = authToken || localStorage.getItem('token');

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
          `${PORTAL_SVC}/api/portal/recruiter/candidate/${userId}/recommendations?role=${encodeURIComponent(role)}`,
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
  }, [userId, token, role]);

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
          <h2 className="text-lg font-bold text-gray-900">{error || 'Candidate record not found'}</h2>
          <button
            onClick={() => navigate(-1)}
            className="mt-4 px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-semibold"
          >
            Back to Recruiter Portal
          </button>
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
      <div className="max-w-5xl mx-auto space-y-6">

        {/* Navigation & Read-Only Banner */}
        <div className="flex items-center justify-between">
          <button
            onClick={() => navigate('/portal')}
            className="flex items-center text-sm font-semibold text-gray-600 hover:text-gray-900 transition-colors"
          >
            <ArrowLeft className="w-4 h-4 mr-1.5" /> Back to Recruiter Dashboard
          </button>

          <span className="flex items-center px-3 py-1 bg-amber-50 text-amber-800 border border-amber-200 text-xs font-semibold rounded-full">
            <ShieldCheck className="w-3.5 h-3.5 mr-1.5 text-amber-600" /> Shared by the candidate · read-only
          </span>
        </div>

        {/* Candidate Profile Header Card */}
        <div className="card p-6 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div className="flex items-center gap-3">
            <div className="p-3 bg-indigo-50 text-indigo-600 rounded-xl">
              <User className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Candidate Evaluation Report</h1>
              <p className="text-xs text-gray-500 mt-0.5">ID: <span className="font-mono">{userId}</span></p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right">
              <span className="text-xs text-gray-400 block font-medium">ASSESSMENT PATHWAY</span>
              <span className="text-sm font-bold text-gray-800">{data.pathway || '—'}</span>
            </div>
            <div className="h-8 w-px bg-gray-200 mx-2" />
            <div className="text-right">
              <span className="text-xs text-gray-400 block font-medium">RECENT LEVEL</span>
              <span className="text-sm font-bold text-indigo-600">{primary}</span>
            </div>
          </div>
        </div>

        {/* Competency & Status Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="card p-5 flex items-center justify-between">
            <div>
              <span className="text-xs font-semibold text-gray-500 block">PROFICIENCY LEVEL</span>
              <span className={`inline-block mt-2 px-3 py-1 rounded-lg text-sm font-bold border ${color}`}>{badge}</span>
              {assessed && <span className="block text-xs text-gray-400 mt-2">{data.overall_score} / {upper} (estimate)</span>}
            </div>
            <Award className="w-8 h-8 text-indigo-500 opacity-80" />
          </div>

          <div className="card p-5 flex items-center justify-between" title={fit?.method}>
            <div>
              <span className="text-xs font-semibold text-gray-500 block">SUITABILITY{role ? ` · ${role}` : ''}</span>
              {fit ? (
                <>
                  <span className="text-xl font-bold text-gray-900 mt-1 block">{fit.score} / 100</span>
                  <span className="text-xs text-gray-500">{fit.verdict}: {fit.candidate_level} vs required {fit.required_level}</span>
                </>
              ) : <span className="text-sm text-gray-400 mt-1 block">Not available</span>}
            </div>
            <FileText className="w-8 h-8 text-indigo-500 opacity-80" />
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
              ) : <span className="text-sm text-gray-400 mt-1 block">Needs two assessments</span>}
            </div>
            <TrendingUp className="w-8 h-8 text-indigo-500 opacity-80" />
          </div>
        </div>

        {/* Criterion profile */}
        {data.criteria && (
          <div className="card p-6">
            <h2 className="text-md font-bold text-gray-900 flex items-center mb-4">
              <BarChart2 className="w-4 h-4 mr-2 text-indigo-600" /> Criterion profile (recent assessments)
            </h2>
            <div className="space-y-3">
              {Object.entries(CRITERIA).map(([k, label]) => (
                <div key={k}>
                  <div className="flex justify-between text-xs mb-1"><span className="text-gray-600">{label}</span><span className="font-bold">{data.criteria[k] ?? '—'}</span></div>
                  <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                    <div className="h-2 bg-indigo-500" style={{ width: `${((data.criteria[k] || 0) / upper) * 100}%` }} />
                  </div>
                </div>
              ))}
            </div>
            <p className="text-xs text-gray-400 mt-3">Pronunciation is not scored by Linguify.</p>
          </div>
        )}

        {/* Exploratory job model */}
        <div className="card p-6">
          <h3 className="text-md font-bold text-gray-900 mb-1">Related occupations (exploratory)</h3>
          <p className="text-xs text-gray-500 mb-4">{data.model_note}</p>
          <div className="space-y-3">
            {(data.top_recommendations || []).map((rec, index) => (
              <div key={index} className="p-3 rounded-xl border border-gray-200">
                <div className="flex justify-between items-center mb-1">
                  <span className="text-sm font-medium text-gray-800">{index + 1}. {rec.occupation}</span>
                  <span className="text-xs text-indigo-600 font-semibold">{rec.relative_likelihood}% relative</span>
                </div>
                <div className="w-full bg-gray-100 h-2 rounded-full overflow-hidden">
                  <div className="bg-indigo-500 h-full rounded-full" style={{ width: `${rec.relative_likelihood}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-6 space-y-4">
          <h2 className="text-md font-bold text-gray-900 flex items-center">
            <AlertCircle className="w-4 h-4 mr-2 text-indigo-600" />
            Main area to improve
          </h2>
          <div className="p-4 bg-gray-50 rounded-xl border border-gray-200 text-sm text-gray-700 leading-relaxed">
            {fit?.weakest_criterion ? `Weakest criterion: ${CRITERIA[fit.weakest_criterion] || fit.weakest_criterion}. ` : ''}
            Scores are practice estimates, not official IELTS or CEFR results.
          </div>
        </div>

      </div>
    </AppShell>
  );
}
