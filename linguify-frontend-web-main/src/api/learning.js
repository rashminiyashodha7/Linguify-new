import api from './apiInstance';

const BASE_URL = import.meta.env.VITE_LEARNING_URL;

export const fetchDashboardData = () => api.get(`${BASE_URL}/dashboard`);
export const fetchRoadmap = () => api.get(`${BASE_URL}/roadmap`);