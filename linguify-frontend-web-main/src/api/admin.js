import api from './apiInstance';

const IDENTITY = import.meta.env.VITE_IDENTITY_URL;          // /api/auth
const PORTAL = `${import.meta.env.VITE_PORTAL_SVC_URL}/api/portal/admin`;

// Overview, payments and erasure (portal)
export const fetchOverview = () => api.get(`${PORTAL}/overview`);
export const setBillingMode = (mode) => api.post(`${PORTAL}/settings/billing`, { mode });
export const fetchPayments = (params) => api.get(`${PORTAL}/payments`, { params });
export const eraseUser = (id) => api.post(`${PORTAL}/users/${id}/erase`);

// Accounts (identity)
export const fetchUsers = (params) => api.get(`${IDENTITY}/admin/users`, { params });
export const createUser = (body) => api.post(`${IDENTITY}/admin/users`, body);
export const updateUser = (id, body) => api.patch(`${IDENTITY}/admin/users/${id}`, body);
export const setUserStatus = (id, status) => updateUser(id, { status });
export const resetPassword = (id) => api.post(`${IDENTITY}/admin/users/${id}/reset-password`);
export const fetchAudit = (params) => api.get(`${IDENTITY}/admin/audit`, { params });

// One user, plans (portal)
export const fetchUserDetail = (id) => api.get(`${PORTAL}/users/${id}/detail`);
export const grantPlan = (id, body) => api.post(`${PORTAL}/users/${id}/plan`, body);
export const cancelSubscription = (subId) => api.post(`${PORTAL}/subscriptions/${subId}/cancel`);

// Reported messages (safeguarding): only a message a participant reported can be opened, and each opening is audited
export const fetchMessageReports = () => api.get(`${PORTAL}/message-reports`);
export const openReportedMessage = (id) => api.get(`${PORTAL}/message-reports/${id}/message`);
export const resolveMessageReport = (id, status) => api.post(`${PORTAL}/message-reports/${id}`, { status });

// Messages from the public contact form
export const fetchContactMessages = () => api.get(`${import.meta.env.VITE_PORTAL_SVC_URL}/api/portal/admin/contact`);
export const replyContact = (id, message) => api.post(`${import.meta.env.VITE_PORTAL_SVC_URL}/api/portal/admin/contact/${id}/reply`, { message }, { timeout: 60000 });
export const setContactStatus = (id, status) => api.post(`${import.meta.env.VITE_PORTAL_SVC_URL}/api/portal/admin/contact/${id}`, { status });

// Classes and messages (portal)
export const fetchClasses = () => api.get(`${PORTAL}/classes`);
export const fetchClassStudents = (code) => api.get(`${PORTAL}/classes/${code}/students`);
export const fetchMessages = (status) => api.get(`${PORTAL}/messages`, { params: { status } });

// Questions (portal -> orchestrator)
export const fetchBanks = () => api.get(`${PORTAL}/questions/banks`);
export const fetchRecentQuestions = (params) => api.get(`${PORTAL}/questions/recent`, { params });

// CSV downloads need the sign-in token, so they are fetched as a file and saved from the browser
async function download(url, params, filename) {
  const res = await api.get(url, { params, responseType: 'blob', timeout: 120000 });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(res.data);
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export const exportUsers = (params) => download(`${IDENTITY}/admin/users/export`, params, 'linguify-users.csv');
export const exportPayments = (params) => download(`${PORTAL}/payments/export`, params, 'linguify-payments.csv');

// Recruiter trust: organization verification and learners' reports
export const setOrgVerified = (id, verified) => updateUser(id, { org_verified: verified });
export const approveAndVerify = (id) => updateUser(id, { status: 'active', org_verified: true });
export const fetchRecruiterReports = (status) => api.get(`${PORTAL}/recruiter-reports`, { params: { status } });
export const resolveRecruiterReport = (id, status) => api.post(`${PORTAL}/recruiter-reports/${id}`, { status });
