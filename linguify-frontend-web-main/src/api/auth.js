import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_IDENTITY_URL;

// the password goes with the request only to be checked (too short, too common, contains the e-mail) before a code
// is sent; it is not stored until the account is created
export const sendOtp = (email, password) => api.post(`${BASE_URL}/send-otp`, password === undefined ? { email } : { email, password });
export const register = (data) => api.post(`${BASE_URL}/register`, data);
// checks the sign-up code at step 2 (it is used up only when the account is created)
export const checkOtp = (email, otp) => api.post(`${BASE_URL}/check-otp`, { email, otp });
export const login = (data) => api.post(`${BASE_URL}/login`, data);
// forgotten password: request a code, verify it, set the new password (signed out)
export const forgotPassword = (email) => api.post(`${BASE_URL}/password/forgot`, { email });
export const verifyResetCode = (email, code) => api.post(`${BASE_URL}/password/verify`, { email, code });
export const resetPassword = (data) => api.post(`${BASE_URL}/password/reset`, data);
export const joinClass = (classCode) => api.post(`${BASE_URL}/join-class`, { class_code: classCode });
export const leaveClass = (classCode) => api.post(`${BASE_URL}/leave-class`, { class_code: classCode });
// Learner consent: whether recruiters may see the profile (off by default; never for school students)
export const getPrivacy = () => api.get(`${BASE_URL}/privacy`);
export const setPrivacy = (recruiterVisible) => api.put(`${BASE_URL}/privacy`, { recruiter_visible: recruiterVisible });
// whether recruiters may also open the full session reports (answers, corrections): a separate choice
export const setShareSessions = (share) => api.put(`${BASE_URL}/privacy`, { share_sessions: share });
// Profile fields the user edits themselves (name, country, interface language, job field)
export const updateProfile = (data) => api.put(`${BASE_URL}/profile`, data);
// The learner's own goal (before the dashboard, editable later) and the shareable profile link
export const getGoal = () => api.get(`${BASE_URL}/goal`);
export const saveGoal = (data) => api.put(`${BASE_URL}/goal`, data);
export const getShare = () => api.get(`${BASE_URL}/share`);
export const setShare = (data) => api.put(`${BASE_URL}/share`, data);

// Purpose-bound shares: a CV / LinkedIn link, or one application to one employer; each revocable, with a log
export const fetchShares = () => api.get(`${BASE_URL}/shares`);
export const createShare = (data) => api.post(`${BASE_URL}/shares`, data);
export const updateShare = (id, data) => api.put(`${BASE_URL}/shares/${id}`, data);
export const revokeShare = (id) => api.delete(`${BASE_URL}/shares/${id}`);
export const fetchShareViews = (id) => api.get(`${BASE_URL}/shares/${id}/views`);
// A recruiter's organisation or a teacher's institution (verified by an administrator)
export const getOrganisation = () => api.get(`${BASE_URL}/organisation`);
export const saveOrganisation = (data) => api.put(`${BASE_URL}/organisation`, data);
// known Sri Lankan schools / universities, for the teacher sign-up suggestions
export const fetchInstitutions = () => api.get(`${BASE_URL}/institutions`);

// Account settings (every role)
export const getProfile = () => api.get(`${BASE_URL}/profile`);
export const saveProfile = (data) => api.put(`${BASE_URL}/profile`, data);
export const checkUsername = (u) => api.get(`${BASE_URL}/username-available`, { params: { u } });
export const uploadAvatar = (file) => { const f = new FormData(); f.append('avatar', file); return api.put(`${BASE_URL}/profile/avatar`, f); };
export const removeAvatar = () => api.delete(`${BASE_URL}/profile/avatar`);
export const changePassword = (data) => api.put(`${BASE_URL}/account/password`, data);
export const requestEmailChange = (data) => api.post(`${BASE_URL}/account/email`, data);
export const confirmEmailChange = (code) => api.post(`${BASE_URL}/account/email/confirm`, { code });
export const fetchSecurity = () => api.get(`${BASE_URL}/account/security`);
export const signOutOthers = () => api.post(`${BASE_URL}/account/signout-others`);
export const fetchNotifications = () => api.get(`${BASE_URL}/account/notifications`);
export const saveNotifications = (data) => api.put(`${BASE_URL}/account/notifications`, data);
