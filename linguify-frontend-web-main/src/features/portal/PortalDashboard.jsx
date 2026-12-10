import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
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
  ShieldAlert,
  ClipboardCheck,
  MessageSquare
} from 'lucide-react';

import PlanCard from '../billing/PlanCard';
import TeacherWorkbench from './TeacherWorkbench';
import TeacherReviews from './TeacherReviews';
import { TeacherJoinRequests } from '../learner/JoinRequests';
import Conversations, { Initials } from '../../components/chat/Conversations';
import Dialog from '../../components/Dialog';
import { fetchUnread } from '../../api/portal';
import RecruiterHub from './RecruiterHub';
import AppShell, { PageHeader } from '../../components/AppShell';
import { useI18n } from '../../i18n';
import { BANNERS } from '../../assets/images';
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
      <span className="badge-gray whitespace-nowrap">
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
        <span className="badge-green whitespace-nowrap">
          <CheckCircle2 className="h-3.5 w-3.5" /> On track
        </span>
      );
    case 'YELLOW':
      return (
        <span className="badge-amber whitespace-nowrap">
          <HelpCircle className="h-3.5 w-3.5" /> Practice needed
        </span>
      );
    default:
      return (
        <span className="badge-red whitespace-nowrap">
          <AlertCircle className="h-3.5 w-3.5" /> Needs support
        </span>
      );
  }
};

// --- STUDENT TABLE CELLS (shared by the wide table and the narrow card list) ---
function StudentName({ st }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <Initials name={st.full_name || st.email} />
      <div className="min-w-0">
        <p className="truncate font-semibold text-slate-900">
          {st.full_name}{st.username && <span className="ml-1 text-xs font-normal text-slate-400">@{st.username}</span>}
        </p>
        <p className="truncate text-xs text-slate-500">{st.email}{st.role ? ` · ${st.role}` : ''}</p>
      </div>
    </div>
  );
}

function LevelCell({ st }) {
  const { primary, badge, color } = formatStudentCompetency(st.overall_score, st.pathway);
  return (
    <div className="flex flex-col items-start gap-1">
      <span className="text-sm font-bold text-brand-700">{primary}</span>
      <span className={`rounded-md border px-2 py-0.5 text-xs font-semibold ${color}`}>{badge}</span>
    </div>
  );
}

function CriteriaCell({ st }) {
  if (!st.criteria) return <span className="text-slate-400">—</span>;
  return (
    <span className="inline-flex flex-wrap gap-x-2 gap-y-0.5">
      {Object.entries(CRIT_SHORT).map(([k, label]) => (
        <span key={k} className="whitespace-nowrap">{label} <strong>{st.criteria[k] ?? '—'}</strong></span>
      ))}
    </span>
  );
}

// Improvement index (thesis Eq. 3.9) needs three assessed sessions; until then show how far along the learner is.
function ProgressCell({ st }) {
  const { t } = useI18n();
  const ii = st.improvement_index;
  if (ii && typeof ii.value === 'number') {
    return (
      <span className={`whitespace-nowrap text-sm font-semibold ${ii.value >= 0 ? 'text-green-700' : 'text-red-700'}`}>
        {ii.value >= 0 ? '+' : ''}{Math.round(ii.value * 100)}%
      </span>
    );
  }
  const n = Math.min(3, st.total_sessions || 0);
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-xs text-slate-500" title={t('dash.improvementHelp')}>
      <span className="flex gap-0.5">{[0, 1, 2].map((i) => <span key={i} className={`h-1.5 w-4 rounded-full ${i < n ? 'bg-brand-500' : 'bg-slate-200'}`} />)}</span>
      {n}/3
    </span>
  );
}

export default function PortalDashboard({ user: propUser }) {
  const navigate = useNavigate();
  const { user: authUser, token: authToken, logout } = useAuth();
  
  const { t } = useI18n();
  const user = authUser || propUser;
  const token = authToken;

  const userRole = user?.role?.toLowerCase() || '';
  const isTeacher = userRole === 'teacher';
  const isRecruiter = userRole === 'recruiter';

  const [activeTab, setActiveTab] = useState(isRecruiter ? 'recruiter' : 'teacher');
  const [params, setParams] = useSearchParams();
  const teacherTab = ['classes', 'reviews', 'messages'].includes(params.get('tab')) ? params.get('tab') : 'classes';
  const openTab = (k) => setParams(k === 'classes' ? {} : { tab: k });
  const [reviewsWaiting, setReviewsWaiting] = useState(0);
  const [unreadMsgs, setUnreadMsgs] = useState(0);
  const [threadToOpen, setThreadToOpen] = useState(null);
  const [rosters, setRosters] = useState({});
  const [inviteError, setInviteError] = useState('');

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
        setRosters((r) => ({ ...r, [code]: (data.students || []).map((x) => ({ id: x.id, full_name: x.full_name, username: x.username, email: x.email })) }));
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
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        showToast(t('portal.invitesSent', { n: data.sent ?? emailList.length }));
        setInviteEmails('');
        setInviteError('');
        setShowInviteModal(false);
      } else {
        setInviteError(data.error || t('chat.failed'));
      }
    } catch (err) {
      setInviteError(t('chat.failed'));
    }
  };

  useEffect(() => {
    if (activeTab === 'teacher' && isTeacher) {
      fetchClassrooms();
    }
  }, [activeTab, isTeacher, isRecruiter]);

  useEffect(() => {
    if (selectedClass && isTeacher) {
      fetchClassStudents(selectedClass.class_code);
    }
  }, [selectedClass]);

  // unread messages and waiting reviews for the tab badges, also when the teacher is on another tab
  useEffect(() => {
    if (!isTeacher) return undefined;
    const load = () => fetchUnread().then((r) => {
      setUnreadMsgs(r.data.messages || 0);
      if (typeof r.data.reviews_waiting === 'number') setReviewsWaiting(r.data.reviews_waiting);
    }).catch(() => {});
    load();
    const id = setInterval(load, 30000);
    return () => clearInterval(id);
  }, [isTeacher]);

  // "Message" on a student row: open (or start) the conversation in the Messages tab
  const messageStudent = (st) => {
    setThreadToOpen({ classCode: selectedClass?.class_code, learnerId: st.id });
    openTab('messages');
  };

  const copyCode = (code) => {
    navigator.clipboard.writeText(code);
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  return (
    <AppShell wide>
        <PageHeader
          image={isTeacher ? BANNERS.teacher : BANNERS.recruiter}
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
          <div role="status" className="mt-4 flex items-center justify-between rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800 shadow-card">
            <span>{toastMessage}</span>
            <button onClick={() => setToastMessage('')}><X className="w-4 h-4" /></button>
          </div>
        )}

        {/* TEACHER PORTAL VIEW: classes, review requests, messages */}
        {isTeacher && (
          <div className="tabbar mt-8 mb-6" role="tablist">
            {[['classes', Users, null], ['reviews', ClipboardCheck, reviewsWaiting], ['messages', MessageSquare, unreadMsgs]].map(([k, Icon, n]) => (
              <button key={k} role="tab" aria-selected={teacherTab === k} onClick={() => openTab(k)}
                className={`tab ${teacherTab === k ? 'tab-active' : ''}`}>
                <Icon size={16} />{t(`portal.tab.${k}`)}
                {n ? <span className="tab-count-alert">{n}</span> : null}
              </button>
            ))}
          </div>
        )}

        {isTeacher && teacherTab === 'classes' && (
          <TeacherJoinRequests onDecided={(r, d) => { if (d === 'approve') { showToast(t('jr.added', { name: r.learner?.name })); if (selectedClass?.id === r.class_id) fetchClassStudents(selectedClass.class_code); } }} />
        )}
        {isTeacher && teacherTab === 'classes' && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
            {/* Sidebar */}
            <div className="card h-fit overflow-hidden lg:col-span-1">
              <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
                <h2 className="text-sm font-semibold text-slate-900">{t('portal.classrooms')} <span className="ml-1 font-normal text-slate-400">{classrooms.length}</span></h2>
                <button onClick={() => setShowCreateClassModal(true)} className="btn-ghost btn-sm" title={t('portal.newClass')} aria-label={t('portal.newClass')}>
                  <PlusCircle className="h-4 w-4" />
                </button>
              </div>
              {classrooms.length === 0 ? (
                <div className="px-4 py-8 text-center text-sm text-slate-500">{t('portal.noClasses')}</div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {classrooms.map((cls) => (
                    <li key={cls.id}>
                      <button onClick={() => setSelectedClass(cls)} aria-current={selectedClass?.id === cls.id ? 'true' : undefined}
                        className={`block w-full border-l-2 px-4 py-3 text-left transition-colors ${selectedClass?.id === cls.id ? 'border-brand-600 bg-slate-50' : 'border-transparent hover:bg-slate-50'}`}>
                        <div className="truncate text-sm font-semibold text-slate-900">{cls.class_name}</div>
                        <div className="mt-0.5 text-xs text-slate-500">{t('portal.codeLabel')} <span className="font-mono text-slate-700">{cls.class_code}</span></div>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {/* Main Classroom Panel */}
            <div className="card min-w-0 p-5 sm:p-6 lg:col-span-3">
              {selectedClass ? (
                <>
                  <div className="flex flex-col justify-between gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-center">
                    <div className="min-w-0">
                      <h2 className="text-lg font-semibold text-slate-900">{selectedClass.class_name}</h2>
                      <p className="mt-0.5 text-sm text-slate-500">{selectedClass.description || t('portal.noDescription')}</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-3">
                      <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5">
                        <span className="text-xs font-medium text-slate-500">{t('portal.codeLabel')}</span>
                        <span className="font-mono text-sm font-semibold text-slate-900">{selectedClass.class_code}</span>
                        <button onClick={() => copyCode(selectedClass.class_code)} className="text-slate-400 hover:text-slate-600" aria-label={t('portal.copyCode')}>
                          {copiedCode ? <Check className="h-4 w-4 text-green-600" /> : <Copy className="h-4 w-4" />}
                        </button>
                      </div>
                      <button onClick={() => setShowInviteModal(true)} className="btn-primary btn-sm"><UserPlus className="h-4 w-4" />{t('portal.invite')}</button>
                    </div>
                  </div>

                  {/* Student progress: a table on wide screens, cards on narrow ones */}
                  <div className="mt-6">
                    <h3 className="mb-3 text-sm font-semibold text-slate-900">{t('portal.enrolled', { n: students.length })}</h3>
                    {loading ? (
                      <div className="space-y-2">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-14" />)}</div>
                    ) : students.length === 0 ? (
                      <div className="rounded-lg border border-dashed border-slate-300 py-12 text-center">
                        <Mail className="mx-auto mb-2 h-8 w-8 text-slate-400" />
                        <p className="text-sm text-slate-600">{t('portal.noStudents')}</p>
                      </div>
                    ) : (
                      <>
                        <div className="hidden overflow-x-auto xl:block">
                          <table className="w-full min-w-[60rem] border-collapse text-left">
                            <thead>
                              <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                                <th className="whitespace-nowrap px-3 py-3">{t('portal.colStudent')}</th>
                                <th className="whitespace-nowrap px-3 py-3">{t('portal.colLevel')}</th>
                                <th className="whitespace-nowrap px-3 py-3">{t('portal.colStatus')}</th>
                                <th className="whitespace-nowrap px-3 py-3" title={t('portal.colCriteriaHelp')}>{t('portal.colCriteria')}</th>
                                <th className="whitespace-nowrap px-3 py-3" title={t('portal.colProgressHelp')}>{t('portal.colProgress')}</th>
                                <th className="px-3 py-3">{t('portal.colWeakness')}</th>
                                <th className="px-3 py-3"><span className="sr-only">{t('portal.colActions')}</span></th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 text-sm">
                              {students.map((st) => (
                                <tr key={st.id} className="align-top hover:bg-slate-50/80">
                                  <td className="px-3 py-3"><StudentName st={st} /></td>
                                  <td className="whitespace-nowrap px-3 py-3"><LevelCell st={st} /></td>
                                  <td className="whitespace-nowrap px-3 py-3">
                                    {getStatusBadge(st.status_color, st.overall_score, st.pathway)}
                                    {st.pending_review > 0 && <div className="mt-1 text-xs font-semibold text-amber-700">{t('portal.toReview', { n: st.pending_review })}</div>}
                                  </td>
                                  <td className="whitespace-nowrap px-3 py-3 text-xs text-slate-700"><CriteriaCell st={st} /></td>
                                  <td className="whitespace-nowrap px-3 py-3"><ProgressCell st={st} /></td>
                                  <td className="max-w-xs px-3 py-3 text-xs leading-relaxed text-slate-600">{st.weakness}</td>
                                  <td className="px-3 py-3"><button onClick={() => messageStudent(st)} className="btn-ghost btn-sm" title={t('portal.messageStudent')}><MessageSquare size={15} /></button></td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <ul className="space-y-3 xl:hidden">
                          {students.map((st) => (
                            <li key={st.id} className="rounded-xl border border-slate-200 p-4">
                              <div className="flex items-start justify-between gap-3">
                                <StudentName st={st} />
                                <button onClick={() => messageStudent(st)} className="btn-ghost btn-sm shrink-0" aria-label={t('portal.messageStudent')}><MessageSquare size={15} /></button>
                              </div>
                              <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                                <div><dt className="text-xs text-slate-500">{t('portal.colLevel')}</dt><dd className="mt-0.5"><LevelCell st={st} /></dd></div>
                                <div><dt className="text-xs text-slate-500">{t('portal.colStatus')}</dt><dd className="mt-0.5">{getStatusBadge(st.status_color, st.overall_score, st.pathway)}</dd></div>
                                <div><dt className="text-xs text-slate-500">{t('portal.colCriteria')}</dt><dd className="mt-0.5 text-xs"><CriteriaCell st={st} /></dd></div>
                                <div><dt className="text-xs text-slate-500">{t('portal.colProgress')}</dt><dd className="mt-0.5"><ProgressCell st={st} /></dd></div>
                              </dl>
                              {st.weakness && <p className="mt-3 text-xs text-slate-600"><span className="font-semibold">{t('portal.colWeakness')}:</span> {st.weakness}</p>}
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                </>
              ) : (
                <div className="py-20 text-center text-sm text-slate-500">{t('portal.selectClass')}</div>
              )}
            </div>
          </div>
        )}

        {isTeacher && teacherTab === 'reviews' && (
          <div className="space-y-6">
            <TeacherReviews initial={params.get('request')} onCount={setReviewsWaiting} />
            <TeacherWorkbench token={token} onReviewed={() => selectedClass && fetchClassStudents(selectedClass.class_code)} />
          </div>
        )}

        {isTeacher && teacherTab === 'messages' && (
          <Conversations side="teacher" classes={classrooms} students={rosters} initialThread={params.get('thread') || threadToOpen}
            height="h-[min(44rem,calc(100dvh-12rem))]" onUnread={setUnreadMsgs} />
        )}

        {/* RECRUITER: requirements, applicants verified from their links, the opted-in pool, requests */}
        {isRecruiter && activeTab === 'recruiter' && <RecruiterHub />}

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

      {/* Create a class */}
      <Dialog open={showCreateClassModal} onClose={() => setShowCreateClassModal(false)} title={t('portal.createTitle')} icon={PlusCircle}>
        <form onSubmit={handleCreateClass} className="space-y-4">
          <div>
            <label className="label" htmlFor="new-class-name">{t('portal.className')}</label>
            <input id="new-class-name" type="text" required maxLength={100} value={newClassName} onChange={(e) => setNewClassName(e.target.value)}
              placeholder={t('portal.classNamePh')} className="input" />
          </div>
          <div>
            <label className="label" htmlFor="new-class-desc">{t('portal.classDesc')}</label>
            <textarea id="new-class-desc" rows={3} value={newClassDesc} onChange={(e) => setNewClassDesc(e.target.value)} placeholder={t('portal.classDescPh')} className="input resize-y" />
          </div>
          <div className="flex justify-end gap-3 pt-1">
            <button type="button" onClick={() => setShowCreateClassModal(false)} className="btn-secondary">{t('common.cancel')}</button>
            <button type="submit" className="btn-primary">{t('portal.createButton')}</button>
          </div>
        </form>
      </Dialog>

      {/* Invite learners: Linguify e-mails the class code on the teacher's behalf */}
      <Dialog open={showInviteModal} onClose={() => setShowInviteModal(false)} title={t('portal.inviteTitle', { code: selectedClass?.class_code })} icon={UserPlus}>
        <form onSubmit={handleSendInvites} className="space-y-4">
          <div>
            <label className="label" htmlFor="invite-emails">{t('portal.inviteEmails')}</label>
            <textarea id="invite-emails" rows={4} required value={inviteEmails} onChange={(e) => setInviteEmails(e.target.value)}
              placeholder="student1@school.lk, student2@gmail.com" className="input resize-y" />
            <p className="hint">{t('portal.inviteHint')}</p>
          </div>
          {inviteError && <p className="rounded-lg bg-red-50 p-2.5 text-sm text-red-700">{inviteError}</p>}
          <div className="flex justify-end gap-3 pt-1">
            <button type="button" onClick={() => setShowInviteModal(false)} className="btn-secondary">{t('common.cancel')}</button>
            <button type="submit" className="btn-primary"><Mail className="h-4 w-4" />{t('portal.sendInvites')}</button>
          </div>
        </form>
      </Dialog>
    </AppShell>
  );
}