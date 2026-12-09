import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_IDENTITY_URL;

// In-app notifications (the bell)
export const fetchNotices = (since) => api.get(`${BASE_URL}/notifications`, { params: since != null ? { since } : {}, timeout: 15000 });
export const fetchNoticeSummary = () => api.get(`${BASE_URL}/notifications/summary`, { timeout: 10000 });
export const markNoticesRead = (ids) => api.post(`${BASE_URL}/notifications/read`, ids ? { ids } : { all: true });
export const markNoticesSeen = (upTo) => api.post(`${BASE_URL}/notifications/read`, { up_to: upTo });
export const deleteNotice = (id) => api.delete(`${BASE_URL}/notifications/${id}`);

// Interface preferences that follow the account: theme, first-visit guide
export const fetchPreferences = () => api.get(`${BASE_URL}/preferences`);
export const savePreferences = (data) => api.put(`${BASE_URL}/preferences`, data);

// Feedback: the occasional rating prompt and the form in Settings
export const askFeedback = (trigger) => api.post(`${BASE_URL}/feedback/ask`, { trigger });
export const dismissFeedback = () => api.post(`${BASE_URL}/feedback/dismiss`);
export const sendFeedback = (data) => api.post(`${BASE_URL}/feedback`, data);
export const fetchAdminFeedback = (status) => api.get(`${BASE_URL}/admin/feedback`, { params: status ? { status } : {} });
export const setFeedbackStatus = (id, status) => api.patch(`${BASE_URL}/admin/feedback/${id}`, { status });
