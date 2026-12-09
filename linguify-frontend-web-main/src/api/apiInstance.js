import axios from 'axios';
import { getToken, clearSession } from '../utils/session';

const api = axios.create({
  timeout: 30000, // 30s for AI processing
});

// Request Interceptor: Attach JWT from LocalStorage
api.interceptors.request.use(
  (config) => {
    const token = getToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// A rejected sign-in token (signed out everywhere, password changed, account suspended or expired) ends the
// session on this device: the user is sent to sign in again with an explanation
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || '';
    if (error.response?.status === 401 && getToken() && !url.includes('/login')) {
      clearSession();
      if (!window.location.pathname.startsWith('/login')) window.location.href = '/login?session=ended';
    }
    return Promise.reject(error);
  }
);

export default api;
