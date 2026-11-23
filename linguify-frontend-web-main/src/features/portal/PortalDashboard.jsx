import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { 
  Users, 
  UserPlus, 
  PlusCircle, 
  BookOpen, 
  Search, 
  Mail, 
  AlertCircle, 
  CheckCircle2, 
  HelpCircle,
  X,
  Copy,
  Check,
  LogOut,
  ShieldAlert
} from 'lucide-react';

import PlanCard from '../billing/PlanCard';
import TeacherWorkbench from './TeacherWorkbench';
import AppShell, { PageHeader } from '../../components/AppShell';
import { useI18n } from '../../i18n';
const PORTAL_SVC = import.meta.env?.VITE_PORTAL_SVC_URL || "http://localhost:5005";
const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const CRIT_SHORT = { fluency_coherence: 'Flu', lexical_resource: 'Voc', grammar: 'Gra' };

// --- ACCURATE IELTS & CEFR COMPETENCY FORMATTER ---
const formatStudentCompetency = (score, pathway) => {
  if (score === null || score === undefined) {
    return { primary: '—', badge: 'Not assessed', color: 'bg-gray-50 text-gray-500 border-gray-200' };
  }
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

// --- DYNAMIC STATUS BADGE ---
const getStatusBadge = (statusColor, score, pathway) => {
  const numScore = parseFloat(score) || 0;
  const pathwayUpper = (pathway || 'CEFR').toUpperCase();

  // Fix (D09): the back end's status is used; the same thresholds (B2 or above green, B1 amber) apply only if it is missing
  let resolvedStatus = (statusColor || '').toUpperCase();

  if (resolvedStatus === 'GREY') {
    return (
      <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-gray-100 text-gray-600 border border-gray-200 whitespace-nowrap">
        Not assessed
      </span>
    );
  }

  if (!resolvedStatus) {
    if (pathwayUpper.includes('IELTS')) {
      const band = numScore > 9 ? (numScore / 100) * 9 : numScore;
      resolvedStatus = band >= 5.5 ? 'GREEN' : band >= 4.0 ? 'YELLOW' : 'RED';
    } else {
      resolvedStatus = numScore >= 55 ? 'GREEN' : numScore >= 40 ? 'YELLOW' : 'RED';
    }
  }

  switch (resolvedStatus) {
    case 'GREEN':
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-green-100 text-green-800 border border-green-200 whitespace-nowrap">
          <CheckCircle2 className="w-3.5 h-3.5 mr-1 text-green-600" /> On Track
        </span>
      );
    case 'YELLOW':
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200 whitespace-nowrap">
          <HelpCircle className="w-3.5 h-3.5 mr-1 text-amber-600" /> Practice Needed
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold bg-red-100 text-red-800 border border-red-200 whitespace-nowrap">
          <AlertCircle className="w-3.5 h-3.5 mr-1 text-red-600" /> Critical Gaps
        </span>
      );
  }
};

export default function PortalDashboard({ user: propUser }) {
  const navigate = useNavigate();
  const { user: authUser, token: authToken, logout } = useAuth();
  
  const { t } = useI18n();
  const user = authUser || propUser;
  const token = authToken || localStorage.getItem('token');

  const userRole = user?.role?.toLowerCase() || '';
  const isTeacher = userRole === 'teacher';
  const isRecruiter = userRole === 'recruiter';

  const [activeTab, setActiveTab] = useState(isRecruiter ? 'recruiter' : 'teacher');

  // Teacher State
  const [classrooms, setClassrooms] = useState([]);
  const [selectedClass, setSelectedClass] = useState(null);
  const [students, setStudents] = useState([]);
  const [showCreateClassModal, setShowCreateClassModal] = useState(false);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [newClassName, setNewClassName] = useState('');
  const [newClassDesc, setNewClassDesc] = useState('');
  const [inviteEmails, setInviteEmails] = useState('');
  const [copiedCode, setCopiedCode] = useState(false);

  // Recruiter State
  const [candidates, setCandidates] = useState([]);
  const [roleFilter, setRoleFilter] = useState('');
  const [minScoreFilter, setMinScoreFilter] = useState(0);
  const [requiredLevel, setRequiredLevel] = useState('B2');
  const [searchInfo, setSearchInfo] = useState(null);

  // Loading & Feedback
  const [loading, setLoading] = useState(false);
  const [toastMessage, setToastMessage] = useState('');

  const showToast = (msg) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(''), 4000);
  };

  const fetchClassrooms = async () => {
    if (!isTeacher) return;
    try {
      setLoading(true);
      const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/classrooms`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setClassrooms(data.classrooms || []);
        if (data.classrooms.length > 0 && !selectedClass) {
          setSelectedClass(data.classrooms[0]);
        }
      }
    } catch (err) {
      console.error('Error fetching classrooms:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchClassStudents = async (code) => {
    if (!code || !isTeacher) return;
    try {
      setLoading(true);
      const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/classroom/${code}/students`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setStudents(data.students || []);
      }
    } catch (err) {
      console.error('Error fetching students:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateClass = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/classrooms`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ class_name: newClassName, description: newClassDesc })
      });
      if (res.ok) {
        const data = await res.json();
        showToast(`Classroom "${newClassName}" created with code ${data.classroom.class_code}`);
        setNewClassName('');
        setNewClassDesc('');
        setShowCreateClassModal(false);
        fetchClassrooms();
      }
    } catch (err) {
      showToast('Failed to create classroom');
    }
  };

  const handleSendInvites = async (e) => {
    e.preventDefault();
    if (!selectedClass) return;
    
    const emailList = inviteEmails.split(',').map(e => e.trim()).filter(Boolean);
    try {
      const res = await fetch(`${PORTAL_SVC}/api/portal/teacher/invite-student`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          class_code: selectedClass.class_code,
          emails: emailList
        })
      });
      if (res.ok) {
        showToast(`Invitations sent to ${emailList.length} student(s)`);
        setInviteEmails('');
        setShowInviteModal(false);
      }
    } catch (err) {
      showToast('Failed to send invitations');
    }
  };

  const fetchCandidates = async () => {
    if (!isRecruiter) return;
    try {
      setLoading(true);
      const role = roleFilter.trim() || 'General role';
      // the role's required CEFR level is saved, so the suitability score uses it
      await fetch(`${PORTAL_SVC}/api/portal/recruiter/job-requirements`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
        body: JSON.stringify({ role_title: role, min_cefr: requiredLevel })
      });
      const res = await fetch(
        `${PORTAL_SVC}/api/portal/recruiter/candidates?role=${encodeURIComponent(role)}&min_score=${minScoreFilter}`,
        { headers: { 'Authorization': `Bearer ${token}` } }
      );
      if (res.ok) {
        const data = await res.json();
        setCandidates(data.candidates || []);
        setSearchInfo({ role: data.role_title, level: data.required_level, notice: data.notice });
      }
    } catch (err) {
      console.error('Error fetching candidates:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'teacher' && isTeacher) {
      fetchClassrooms();
    } else if (activeTab === 'recruiter' && isRecruiter) {
      fetchCandidates();
    }
  }, [activeTab, isTeacher, isRecruiter]);

  useEffect(() => {
    if (selectedClass && isTeacher) {
      fetchClassStudents(selectedClass.class_code);
    }
  }, [selectedClass]);

  const copyCode = (code) => {
    navigator.clipboard.writeText(code);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  return (
    <AppShell wide>
        <PageHeader
          eyebrow={user?.role}
          title={isTeacher ? t('portal.teacherTitle') : t('portal.recruiterTitle')}
          subtitle={isTeacher ? t('portal.teacherText') : t('portal.recruiterText')}
          actions={isTeacher ? (
            <button onClick={() => setShowCreateClassModal(true)} className="btn-primary"><PlusCircle className="w-4 h-4" />{t('portal.newClass')}</button>
          ) : null}
        />
        {/* Current plan: institution licence or recruiter credits */}
        <PlanCard />

        {/* Toast Notification */}
        {toastMessage && (
          <div className="mt-4 p-4 bg-indigo-50 border border-indigo-200 text-indigo-800 rounded-lg flex items-center justify-between">
            <span>{toastMessage}</span>
            <button onClick={() => setToastMessage('')}><X className="w-4 h-4" /></button>
          </div>
        )}

        {/* TEACHER PORTAL VIEW */}
        {isTeacher && activeTab === 'teacher' && (
          <div className="mt-8 grid grid-cols-1 lg:grid-cols-4 gap-8">
            
            {/* Sidebar */}
            <div className="lg:col-span-1 card p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="section-title">{t('portal.classrooms')}</h2>
                <button
                  onClick={() => setShowCreateClassModal(true)}
                  className="p-1.5 bg-indigo-50 text-indigo-600 hover:bg-indigo-100 rounded-lg transition-colors"
                  title="Create Classroom"
                >
                  <PlusCircle className="w-5 h-5" />
                </button>
              </div>

              {classrooms.length === 0 ? (
                <div className="text-center py-8 text-gray-500 text-sm">
                  {t('portal.noClasses')}
                </div>
              ) : (
                <div className="space-y-2">
                  {classrooms.map((cls) => (
                    <button
                      key={cls.id}
                      onClick={() => setSelectedClass(cls)}
                      className={`w-full text-left p-3 rounded-lg border transition-all ${
                        selectedClass?.id === cls.id
                          ? 'border-indigo-600 bg-indigo-50/50 text-indigo-900 font-medium'
                          : 'border-gray-200 hover:border-gray-300 bg-white text-gray-700'
                      }`}
                    >
                      <div className="font-semibold text-sm">{cls.class_name}</div>
                      <div className="text-xs text-gray-500 mt-1 flex items-center justify-between">
                        <span>Code: <strong className="font-mono text-gray-800">{cls.class_code}</strong></span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Main Classroom Panel */}
            <div className="lg:col-span-3 card p-6">
              {selectedClass ? (
                <>
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-6 border-b border-gray-200">
                    <div>
                      <h2 className="text-2xl font-bold text-gray-900">{selectedClass.class_name}</h2>
                      <p className="text-sm text-gray-500 mt-0.5">{selectedClass.description || "No description provided."}</p>
                    </div>

                    <div className="mt-4 sm:mt-0 flex items-center gap-3">
                      <div className="bg-gray-100 px-3 py-1.5 rounded-lg border border-gray-200 flex items-center gap-2">
                        <span className="text-xs text-gray-500 font-medium">CODE:</span>
                        <span className="font-mono font-bold text-indigo-600">{selectedClass.class_code}</span>
                        <button onClick={() => copyCode(selectedClass.class_code)} className="text-gray-400 hover:text-gray-600">
                          {copiedCode ? <Check className="w-4 h-4 text-green-600" /> : <Copy className="w-4 h-4" />}
                        </button>
                      </div>

                      <button
                        onClick={() => setShowInviteModal(true)}
                        className="flex items-center px-3.5 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-lg text-sm font-semibold transition-colors"
                      >
                        <UserPlus className="w-4 h-4 mr-1.5" /> {t('portal.invite')}
                      </button>
                    </div>
                  </div>

                  {/* Student Progress Table */}
                  <div className="mt-6">
                    <h3 className="section-title mb-4">{t('portal.enrolled', { n: students.length })}</h3>
                    {loading ? (
                      <div className="text-center py-12 text-gray-500">Loading student profiles...</div>
                    ) : students.length === 0 ? (
                      <div className="text-center py-12 bg-gray-50 rounded-lg border border-dashed border-gray-300">
                        <Mail className="w-8 h-8 text-gray-400 mx-auto mb-2" />
                        <p className="text-gray-600 text-sm">{t('portal.noStudents')}</p>
                      </div>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left border-collapse">
                          <thead>
                            <tr className="border-b border-gray-200 text-xs font-semibold text-gray-500 uppercase">
                              <th className="py-3 px-4">Student</th>
                              <th className="py-3 px-4">Pathway</th>
                              <th className="py-3 px-4">Overall Level</th>
                              <th className="py-3 px-4">Status</th>
                              <th className="py-3 px-4" title="Recent averages: fluency, vocabulary, grammar">Criteria</th>
                              <th className="py-3 px-4" title="Normalised gain since the first assessment">Progress</th>
                              <th className="py-3 px-4">Primary Weakness</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-gray-100 text-sm">
                            {students.map((st) => (
                              <tr key={st.id} className="hover:bg-gray-50/80">
                                <td className="py-3 px-4 font-semibold text-gray-900 whitespace-nowrap">{st.full_name}</td>
                                <td className="py-3 px-4 whitespace-nowrap">
                                  <span className="text-xs font-bold px-2.5 py-1 bg-gray-100 rounded-md text-gray-700">
                                    {st.pathway}
                                  </span>
                                </td>
                                <td className="py-3 px-4 whitespace-nowrap">
                                  {(() => {
                                    const { primary, badge, color } = formatStudentCompetency(st.overall_score, st.pathway);
                                    return (
                                      <div className="flex items-center gap-2">
                                        <span className="text-sm font-bold text-indigo-600">{primary}</span>
                                        <span className={`px-2 py-0.5 text-xs font-semibold rounded-md border ${color}`}>
                                          {badge}
                                        </span>
                                      </div>
                                    );
                                  })()}
                                </td>
                                <td className="py-3 px-4 whitespace-nowrap">
                                  {getStatusBadge(st.status_color, st.overall_score, st.pathway)}
                                  {st.pending_review > 0 && (
                                    <span className="ml-2 text-xs font-semibold text-amber-700">{st.pending_review} to review</span>
                                  )}
                                </td>
                                <td className="py-3 px-4 whitespace-nowrap text-xs text-gray-700">
                                  {st.criteria ? Object.entries(CRIT_SHORT).map(([k, label]) => (
                                    <span key={k} className="mr-2">{label} <strong>{st.criteria[k] ?? '—'}</strong></span>
                                  )) : '—'}
                                </td>
                                <td className="py-3 px-4 whitespace-nowrap text-xs">
                                  {st.improvement_index ? (
                                    <span className={st.improvement_index.value >= 0 ? 'text-green-700 font-semibold' : 'text-red-700 font-semibold'}>
                                      {st.improvement_index.value >= 0 ? '+' : ''}{Math.round(st.improvement_index.value * 100)}%
                                    </span>
                                  ) : <span className="text-gray-400">—</span>}
                                </td>
                                <td className="py-3 px-4 text-gray-600 text-xs leading-relaxed max-w-sm">
                                  {st.weakness}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </>
              ) : (
                <div className="text-center py-20 text-gray-400">
                  {t('portal.selectClass')}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Review queue and student messages */}
        {isTeacher && activeTab === 'teacher' && (
          <TeacherWorkbench token={token} teacherId={user?.id}
            onReviewed={() => selectedClass && fetchClassStudents(selectedClass.class_code)} />
        )}

        {/* RECRUITER PORTAL VIEW */}
        {isRecruiter && activeTab === 'recruiter' && (
          <div className="mt-8 space-y-6">
            <div className="card p-5 flex flex-col md:flex-row gap-4 items-center justify-between">
              <div className="flex-1 w-full md:w-auto flex gap-4">
                <div className="flex-1">
                  <label className="label">{t('portal.targetRole')}</label>
                  <input
                    type="text"
                    value={roleFilter}
                    placeholder="e.g. Customer Service Executive"
                    onChange={(e) => setRoleFilter(e.target.value)}
                    className="w-full px-3.5 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <div>
                  <label className="label">{t('portal.requiredLevel')}</label>
                  <select
                    value={requiredLevel}
                    onChange={(e) => setRequiredLevel(e.target.value)}
                    className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
                  >
                    {LEVELS.map((l) => <option key={l} value={l}>CEFR {l}</option>)}
                  </select>
                </div>

                <div>
                  <label className="label">{t('portal.minScore')}</label>
                  <select
                    value={minScoreFilter}
                    onChange={(e) => setMinScoreFilter(Number(e.target.value))}
                    className="px-3 py-2 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
                  >
                    <option value={0}>All Scores</option>
                    <option value={50}>50+ (Basic)</option>
                    <option value={70}>70+ (Competent)</option>
                    <option value={85}>85+ (Advanced)</option>
                  </select>
                </div>
              </div>

              <button
                onClick={fetchCandidates}
                className="w-full md:w-auto px-5 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold rounded-lg text-sm flex items-center justify-center transition-colors"
              >
                <Search className="w-4 h-4 mr-2" /> {t('portal.search')}
              </button>
            </div>

            {/* Candidates Grid */}
            <div>
              <h2 className="section-title mb-1">{t('portal.pool')}</h2>
              <p className="text-xs text-gray-500 mb-4">
                {searchInfo ? `Suitability for "${searchInfo.role}" (requires CEFR ${searchInfo.level}). ` : ''}
                Only learners who chose to be visible to recruiters are listed. Scores are practice estimates from
                three criteria (pronunciation is not scored), not official test results.
              </p>
              {loading ? (
                <div className="text-center py-16 text-gray-500">Searching candidate profiles...</div>
              ) : candidates.length === 0 ? (
                <div className="text-center py-16 bg-white rounded-xl border border-gray-200 text-gray-500">
                  {t('portal.noCandidates')}
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {candidates.map((cand) => (
                    <div key={cand.user_id} className="card p-5 flex flex-col justify-between">
                      <div>
                        <div className="flex items-start justify-between">
                          <div>
                            <h3 className="font-bold text-gray-900 text-md">{cand.name || cand.email.split('@')[0]}</h3>
                            <p className="text-xs text-gray-500">{cand.email} · {cand.total_sessions || 0} assessments</p>
                          </div>
                          {cand.is_match && (
                            <span className="px-2 py-1 bg-indigo-50 text-indigo-700 font-semibold text-xs rounded border border-indigo-200">
                              {t('portal.meetsLevel')}
                            </span>
                          )}
                        </div>

                        <div className="mt-4 grid grid-cols-2 gap-3 bg-gray-50 p-3 rounded-lg border border-gray-100">
                          <div>
                            <span className="text-xs text-gray-400 block">PATHWAY</span>
                            <span className="font-semibold text-sm text-gray-800">{cand.pathway}</span>
                          </div>
                          <div>
                            <span className="text-xs text-gray-400 block">GRADE / BAND</span>
                            <span className="font-bold text-sm text-indigo-600">{cand.grade_label}</span>
                          </div>
                        </div>

                        <div className="mt-3 flex items-center justify-between text-xs text-gray-500">
                          <span>Overall Level:</span>
                          <span className="font-bold text-gray-900">
                            {formatStudentCompetency(cand.overall_score, cand.pathway).primary}
                          </span>
                        </div>

                        <div className="mt-2">
                          {getStatusBadge(cand.status_color, cand.overall_score, cand.pathway)}
                        </div>

                        {cand.suitability && (
                          <div className="mt-3" title={cand.suitability.method}>
                            <div className="flex justify-between text-xs mb-1">
                              <span className="text-gray-500">Suitability · {cand.suitability.verdict}</span>
                              <span className="font-bold text-gray-900">{cand.suitability.score}/100</span>
                            </div>
                            <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                              <div className={`h-2 ${cand.suitability.score >= 100 ? 'bg-green-500' : cand.suitability.score >= 65 ? 'bg-amber-500' : 'bg-red-500'}`}
                                style={{ width: `${cand.suitability.score}%` }} />
                            </div>
                            <p className="text-[11px] text-gray-500 mt-1">
                              Level {cand.suitability.candidate_level} vs required {cand.suitability.required_level}
                              {cand.suitability.weakest_criterion ? ` · weakest: ${cand.suitability.weakest_criterion.replace('_', ' ')}` : ''}
                            </p>
                          </div>
                        )}
                      </div>

                      <div className="mt-5 pt-3 border-t border-gray-100 flex items-center justify-between">
                        <span className="text-xs text-gray-400">Target: {cand.target_job_role}</span>
                        <button onClick={() => navigate(`/recruiter/candidate/${cand.user_id}?role=${encodeURIComponent(cand.target_job_role || '')}`)} className="text-xs font-bold text-indigo-600 hover:text-indigo-800">
                          {t('portal.viewReport')} →
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Access Fallback */}
        {!isTeacher && !isRecruiter && (
          <div className="mt-12 text-center p-8 bg-white rounded-xl border border-gray-200 max-w-md mx-auto">
            <ShieldAlert className="w-12 h-12 text-amber-500 mx-auto mb-3" />
            <h3 className="text-lg font-bold text-gray-900">Portal Access Restricted</h3>
            <p className="text-sm text-gray-500 mt-1">
              Your account role (<strong className="capitalize">{userRole || 'student'}</strong>) does not have access to staff features.
            </p>
          </div>
        )}

      {/* Modal: Create Class */}
      {showCreateClassModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl">
            <div className="flex items-center justify-between pb-3 border-b border-gray-100">
              <h3 className="text-lg font-bold text-gray-900">Create New Classroom</h3>
              <button onClick={() => setShowCreateClassModal(false)}><X className="w-5 h-5 text-gray-400" /></button>
            </div>

            <form onSubmit={handleCreateClass} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">CLASSROOM NAME</label>
                <input
                  type="text"
                  required
                  value={newClassName}
                  onChange={(e) => setNewClassName(e.target.value)}
                  placeholder="e.g. Advanced Business English - Section A"
                  className="w-full px-3.5 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">DESCRIPTION (OPTIONAL)</label>
                <textarea
                  rows={3}
                  value={newClassDesc}
                  onChange={(e) => setNewClassDesc(e.target.value)}
                  placeholder="Brief summary of syllabus or targets..."
                  className="w-full px-3.5 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>

              <div className="pt-2 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowCreateClassModal(false)}
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-lg text-sm font-semibold"
                >
                  Create Classroom
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal: Invite Students */}
      {showInviteModal && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-xl max-w-md w-full p-6 shadow-xl">
            <div className="flex items-center justify-between pb-3 border-b border-gray-100">
              <h3 className="text-lg font-bold text-gray-900">Invite Students to {selectedClass?.class_code}</h3>
              <button onClick={() => setShowInviteModal(false)}><X className="w-5 h-5 text-gray-400" /></button>
            </div>

            <form onSubmit={handleSendInvites} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-700 mb-1">STUDENT EMAILS (COMMA SEPARATED)</label>
                <textarea
                  rows={4}
                  required
                  value={inviteEmails}
                  onChange={(e) => setInviteEmails(e.target.value)}
                  placeholder="student1@university.edu, student2@university.edu"
                  className="w-full px-3.5 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>

              <div className="pt-2 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-brand-600 hover:bg-brand-700 text-white rounded-lg text-sm font-semibold flex items-center"
                >
                  <Mail className="w-4 h-4 mr-1.5" /> Send Invites
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}