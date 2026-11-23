import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_IDENTITY_URL;

export const sendOtp = (email) => api.post(`${BASE_URL}/send-otp`, { email });
export const register = (data) => api.post(`${BASE_URL}/register`, data);
export const login = (data) => api.post(`${BASE_URL}/login`, data);
export const joinClass = (classCode) => api.post(`${BASE_URL}/join-class`, { class_code: classCode });
// Learner consent: whether recruiters may see the profile (off by default; never for school students)
export const getPrivacy = () => api.get(`${BASE_URL}/privacy`);
export const setPrivacy = (recruiterVisible) => api.put(`${BASE_URL}/privacy`, { recruiter_visible: recruiterVisible });
