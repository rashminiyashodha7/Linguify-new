import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_PORTAL_SVC_URL; // Fix (D18): the variable the configuration defines

// The learner's messages to teachers, with the teachers' replies
export const fetchMyInquiries = () => api.get(`${BASE_URL}/api/portal/student/my-inquiries`);

// Job matching from occupational speaking demand (O*NET 30.2)
export const fetchJobFields = () => api.get(`${BASE_URL}/api/portal/jobs/fields`);
export const searchJobTitles = (q) => api.get(`${BASE_URL}/api/portal/jobs/search`, { params: { q } });
export const fetchJobRecommendations = (field, role, tier) => api.get(`${BASE_URL}/api/portal/jobs/recommendations`, { params: { field: field || undefined, role: role || undefined, tier: tier || undefined } });
export const fetchJobCatalogue = () => api.get(`${BASE_URL}/api/portal/jobs/catalogue`);

// Recruiters' role-specific screening tasks sent to this learner
export const fetchMyScreenings = () => api.get(`${BASE_URL}/api/portal/student/screenings`);
export const decideScreening = (id, decision, note) => api.post(`${BASE_URL}/api/portal/recruiter/screenings/${id}/decision`, { decision, note });
export const declineScreening = (id) => api.post(`${BASE_URL}/api/portal/student/screenings/${id}/decline`);

// Recruiter side of the screening tasks
export const createScreening = (data) => api.post(`${BASE_URL}/api/portal/recruiter/screenings`, data);
export const fetchScreenings = () => api.get(`${BASE_URL}/api/portal/recruiter/screenings`);
export const cancelScreening = (id) => api.delete(`${BASE_URL}/api/portal/recruiter/screenings/${id}`);

// A learner's shared profile (public link, no sign-in)
export const fetchPublicProfile = (token) => api.get(`${BASE_URL}/api/portal/public/profile/${token}`);

// A candidate's score history and session reports (recruiter; the answers only when the learner shares them)
const blob = { responseType: 'blob', timeout: 180000 };
export const fetchCandidateHistory = (userId) => api.get(`${BASE_URL}/api/portal/recruiter/candidate/${userId}/history`);
export const fetchCandidateSession = (userId, sessionId) =>
  api.get(`${BASE_URL}/api/portal/recruiter/candidate/${userId}/sessions/${sessionId}/report`);
export const candidateSessionPdf = (userId, sessionId) =>
  api.get(`${BASE_URL}/api/portal/recruiter/candidate/${userId}/sessions/${sessionId}/report.pdf`, blob);
export const candidateFullPdf = (userId, track) =>
  api.get(`${BASE_URL}/api/portal/recruiter/candidate/${userId}/report.pdf`, { ...blob, params: { track: track || undefined } });

// The same through the learner's profile link (no sign-in)
export const fetchPublicHistory = (token) => api.get(`${BASE_URL}/api/portal/public/profile/${token}/history`);
export const fetchPublicSession = (token, sessionId) =>
  api.get(`${BASE_URL}/api/portal/public/profile/${token}/sessions/${sessionId}/report`);
export const publicSessionPdf = (token, sessionId) =>
  api.get(`${BASE_URL}/api/portal/public/profile/${token}/sessions/${sessionId}/report.pdf`, blob);
export const publicFullPdf = (token, track) =>
  api.get(`${BASE_URL}/api/portal/public/profile/${token}/report.pdf`, { ...blob, params: { track: track || undefined } });

// Recruiter hub: requirement builder, applicants, the opted-in pool, structured invitations
const R = `${BASE_URL}/api/portal/recruiter`;
export const fetchRecruiterStatus = () => api.get(`${R}/status`);
export const fetchDescriptors = (role, roleId, tier) => api.get(`${R}/descriptors`, { params: { role, role_id: roleId || undefined, tier: tier || undefined } });
export const fetchRequirements = () => api.get(`${R}/requirements`);
export const saveRequirement = (data) => api.post(`${R}/requirements`, data);
export const deleteRequirement = (id) => api.delete(`${R}/requirements/${id}`);
export const fetchImpact = (data) => api.post(`${R}/requirements/impact`, data, { timeout: 60000 });
export const addApplicants = (id, links) => api.post(`${R}/requirements/${id}/applicants`, { links }, { timeout: 120000 });
export const fetchApplicants = (id, source) => api.get(`${R}/requirements/${id}/applicants`, { params: { source }, timeout: 60000 });
export const updateApplication = (id, data) => api.patch(`${R}/applications/${id}`, data);
export const removeApplication = (id) => api.delete(`${R}/applications/${id}`);
export const screenBatch = (id, data) => api.post(`${R}/requirements/${id}/screen`, data, { timeout: 120000 });
export const fetchPool = (params) => api.get(`${R}/pool`, { params, timeout: 60000 });
export const sendInvitation = (data) => api.post(`${R}/invitations`, data);
export const fetchSentInvitations = () => api.get(`${R}/invitations`);
export const withdrawInvitation = (id) => api.delete(`${R}/invitations/${id}`);

// The learner's side: requests from recruiters, reports, requirement cards and interest signals
export const fetchInvitations = () => api.get(`${BASE_URL}/api/portal/student/invitations`);
export const respondInvitation = (id, accept) => api.post(`${BASE_URL}/api/portal/student/invitations/${id}/respond`, { accept });
export const reportRecruiter = (data) => api.post(`${BASE_URL}/api/portal/student/report-recruiter`, data);
export const fetchOpportunities = () => api.get(`${BASE_URL}/api/portal/student/opportunities`);
export const signalInterest = (id) => api.post(`${BASE_URL}/api/portal/student/opportunities/${id}/interest`);
export const withdrawInterest = (id) => api.delete(`${BASE_URL}/api/portal/student/opportunities/${id}/interest`);

// Anyone: check a credential or a PDF's code
export const verifyCode = (code) => api.get(`${BASE_URL}/api/portal/public/verify/${encodeURIComponent(code)}`);

// The user's own data: download everything, or delete the account
export const exportMyData = () => api.get(`${BASE_URL}/api/portal/account/export`, { responseType: 'blob', timeout: 120000 });
export const deleteMyAccount = (data) => api.post(`${BASE_URL}/api/portal/account/delete`, data, { timeout: 120000 });

// Classes from the learner's side, messages between learners and teachers, and review requests
const C = `${BASE_URL}/api/portal/classroom`;
export const fetchMyClasses = () => api.get(`${C}/mine`);
export const fetchThreads = (classCode) => api.get(`${C}/threads`, { params: classCode ? { class_code: classCode } : {} });
export const startThread = (data) => api.post(`${C}/threads`, data);
export const fetchThread = (id) => api.get(`${C}/threads/${id}`);
export const sendMessage = (id, body) => api.post(`${C}/threads/${id}/messages`, { body });
export const deleteMessage = (id, messageId) => api.delete(`${C}/threads/${id}/messages/${messageId}`);
export const hideThread = (id) => api.delete(`${C}/threads/${id}`);
export const fetchUnread = () => api.get(`${C}/unread`, { timeout: 10000 });
export const requestReview = (data) => api.post(`${C}/reviews`, data);
export const fetchReviews = (params) => api.get(`${C}/reviews`, { params });
export const fetchReview = (id) => api.get(`${C}/reviews/${id}`);
export const submitClassReview = (id, data) => api.post(`${C}/reviews/${id}/review`, data);
export const withdrawReview = (id) => api.delete(`${C}/reviews/${id}`);

// The learner's CV (PDF or Word, replaced by each upload) and a recruiter's download of a candidate's CV
export const fetchMyCv = () => api.get(`${BASE_URL}/api/portal/profile/cv`);
export const uploadMyCv = (file) => { const f = new FormData(); f.append('file', file); return api.put(`${BASE_URL}/api/portal/profile/cv`, f, { timeout: 60000 }); };
export const deleteMyCv = () => api.delete(`${BASE_URL}/api/portal/profile/cv`);
export const downloadMyCv = () => api.get(`${BASE_URL}/api/portal/profile/cv/file`, { responseType: 'blob' });
export const downloadCandidateCv = (id) => api.get(`${BASE_URL}/api/portal/recruiter/candidate/${id}/cv`, { responseType: 'blob' });
// Public settings (the public web address used in links for LinkedIn and CVs) and the Contact page
export const fetchSiteConfig = () => api.get(`${BASE_URL}/api/portal/site/config`);
export const sendContact = (data) => api.post(`${BASE_URL}/api/portal/site/contact`, data);
// Safeguarding: report one message in a conversation
export const reportMessage = (threadId, messageId, data) => api.post(`${BASE_URL}/api/portal/classroom/threads/${threadId}/messages/${messageId}/report`, data);

/** Saves a downloaded file (an axios blob response) under the server's file name. */
export function saveBlob(res, fallback = 'download') {
  const cd = res.headers?.['content-disposition'] || '';
  const m = /filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i.exec(cd);
  const name = m ? decodeURIComponent(m[1] || m[2]) : fallback;
  const url = URL.createObjectURL(res.data);
  const a = document.createElement('a');
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// Join requests: a learner asks a known teacher (exact e-mail or @username) to add them to a class
export const findTeacher = (q) => api.get(`${C}/teachers/find`, { params: { q } });
export const requestToJoin = (classId, message) => api.post(`${C}/join-requests`, { class_id: classId, message });
export const fetchJoinRequests = () => api.get(`${C}/join-requests`);
export const cancelJoinRequest = (id) => api.delete(`${C}/join-requests/${id}`);
export const decideJoinRequest = (id, decision) => api.post(`${C}/join-requests/${id}/decide`, { decision });
