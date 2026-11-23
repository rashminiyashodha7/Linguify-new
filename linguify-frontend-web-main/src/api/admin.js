import api from './apiInstance';

const IDENTITY = import.meta.env.VITE_IDENTITY_URL;          // /api/auth
const PORTAL = `${import.meta.env.VITE_PORTAL_SVC_URL}/api/portal/admin`;

export const fetchOverview = () => api.get(`${PORTAL}/overview`);
export const fetchPayments = () => api.get(`${PORTAL}/payments`);
export const eraseUser = (id) => api.post(`${PORTAL}/users/${id}/erase`);
export const fetchUsers = (params) => api.get(`${IDENTITY}/admin/users`, { params });
export const setUserStatus = (id, status) => api.patch(`${IDENTITY}/admin/users/${id}`, { status });
