import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_ASSESSMENT_URL;

export const uploadAudio = (formData) => api.post(`${BASE_URL}/submit`, formData, {
  headers: { 'Content-Type': 'multipart/form-data' },
  timeout: 300000
});