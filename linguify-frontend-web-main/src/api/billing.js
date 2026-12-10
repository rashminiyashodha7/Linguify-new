import api from './apiInstance';

const BASE_URL = `${import.meta.env.VITE_PORTAL_SVC_URL || 'http://127.0.0.1:5005'}/api/billing`;

export const fetchPlans = () => api.get(`${BASE_URL}/plans`);
export const fetchMyPlan = () => api.get(`${BASE_URL}/me`);
export const startCheckout = (planCode, seats, email, currency = 'LKR') => api.post(`${BASE_URL}/checkout`, { plan_code: planCode, seats, email, currency });
export const fetchOrder = (orderId) => api.get(`${BASE_URL}/order/${orderId}`);
// demonstration checkout (payment mode "demo"): no money moves
export const fetchDemoOrder = (orderId) => api.get(`${BASE_URL}/demo/${orderId}`);
export const payDemoOrder = (orderId, outcome) => api.post(`${BASE_URL}/demo/${orderId}/pay`, { outcome });

// PayHere needs a normal browser form POST, so the server-made fields are submitted from a hidden form
export const redirectToPayHere = ({ action, fields }) => {
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = action;
  Object.entries(fields).forEach(([name, value]) => {
    const input = document.createElement('input');
    input.type = 'hidden';
    input.name = name;
    input.value = value;
    form.appendChild(input);
  });
  document.body.appendChild(form);
  form.submit();
};
