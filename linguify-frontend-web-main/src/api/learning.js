import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_LEARNING_URL;

export const fetchDashboardData = () => api.get(`${BASE_URL}/dashboard`);
export const fetchRoadmap = () => api.get(`${BASE_URL}/roadmap`);
export const fetchLevelPath = (track) => api.get(`${BASE_URL}/level-path`, { params: { track: track || undefined } });

// The learner's own session reports (every part in full) and the PDF downloads
export const fetchSessionReport = (sessionId) => api.get(`${BASE_URL}/sessions/${sessionId}/report`);
export const sessionReportPdf = (sessionId) =>
  api.get(`${BASE_URL}/sessions/${sessionId}/report.pdf`, { responseType: 'blob', timeout: 120000 });
export const fullReportPdf = (track) =>
  api.get(`${BASE_URL}/report.pdf`, { params: { track: track || undefined }, responseType: 'blob', timeout: 180000 });

// Signed credentials (CV, LinkedIn); every PDF also carries one
export const fetchCredentials = () => api.get(`${BASE_URL}/credentials`);
export const issueCredential = (data) => api.post(`${BASE_URL}/credentials`, data);
export const revokeCredential = (code) => api.delete(`${BASE_URL}/credentials/${code}`);
