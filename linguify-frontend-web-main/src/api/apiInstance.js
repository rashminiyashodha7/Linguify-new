import axios from 'axios';

const api = axios.create({
  timeout: 30000, // 30s for AI processing
});

// Request Interceptor: Attach JWT from LocalStorage
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Handle 401 Unauthorized globally
// api.interceptors.response.use(
//   (response) => response,
//   (error) => {
//     if (error.response?.status === 401) {
//       localStorage.clear();
//       window.location.href = '/login';
//     }
//     return Promise.reject(error);
//   }
// );

api.interceptors.response.use(
    (response) => response,
    (error) => {
      if (error.response?.status === 401) {
        console.error("Unauthorized call to:", error.config.url); // See which service is failing
        // localStorage.clear(); // Comment this out temporarily during debugging
        // window.location.href = '/login'; 
      }
      return Promise.reject(error);
    }
  );

export default api;