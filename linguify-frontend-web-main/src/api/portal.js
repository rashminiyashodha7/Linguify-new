import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_PORTAL_SVC_URL; // Fix (D18): the variable the configuration defines

// The learner's messages to teachers, with the teachers' replies
export const fetchMyInquiries = () => api.get(`${BASE_URL}/api/portal/student/my-inquiries`);
