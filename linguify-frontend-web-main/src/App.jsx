import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { I18nProvider } from './i18n';
import { LEARNER_ROLES, homeFor } from './utils/roles';
import Landing from './features/landing/Landing';
import Register from './features/auth/Register';
import Login from './features/auth/Login';

// Fix (D18): each area is loaded only when it is opened, so the first page downloads far less
const Dashboard = lazy(() => import('./features/learner/Dashboard'));
const SpeakingRoom = lazy(() => import('./features/speaking/SpeakingRoom'));
const PortalDashboard = lazy(() => import('./features/portal/PortalDashboard'));
const CandidateEvaluationView = lazy(() => import('./features/portal/CandidateEvaluationView'));
const AdminDashboard = lazy(() => import('./features/admin/AdminDashboard'));
const Pricing = lazy(() => import('./features/billing/Pricing'));
const BillingReturn = lazy(() => import('./features/billing/BillingReturn'));
const LegalPage = lazy(() => import('./features/legal/LegalPage'));

const Spinner = () => (
  <div className="min-h-screen bg-slate-50 grid place-items-center">
    <div className="h-12 w-12 animate-spin rounded-full border-4 border-brand-100 border-t-brand-600" />
  </div>
);

// Signed-in areas are separated by role: learners, teachers/recruiters, and administrators
const ProtectedRoute = ({ children, allowedRoles }) => {
  const { user, token, loading } = useAuth();
  const location = useLocation();

  if (loading) return <Spinner />;
  if (!token || !user) return <Navigate to="/login" state={{ from: location }} replace />;

  if (allowedRoles) {
    const role = user.role?.toLowerCase();
    if (!allowedRoles.some((r) => r.toLowerCase() === role)) {
      return <Navigate to={homeFor(user.role)} replace />;
    }
  }
  return children;
};

export default function App() {
  const portalRoles = ['Teacher', 'Recruiter'];

  return (
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<Spinner />}>
            <Routes>
              {/* Public */}
              <Route path="/" element={<Landing />} />
              <Route path="/register" element={<Register />} />
              <Route path="/login" element={<Login />} />
              <Route path="/pricing" element={<Pricing />} />
              <Route path="/privacy" element={<LegalPage kind="privacy" />} />
              <Route path="/terms" element={<LegalPage kind="terms" />} />
              <Route path="/billing/return" element={<ProtectedRoute><BillingReturn /></ProtectedRoute>} />

              {/* Learners */}
              <Route path="/dashboard" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><Dashboard /></ProtectedRoute>} />
              <Route path="/speaking-room" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><SpeakingRoom /></ProtectedRoute>} />

              {/* Teachers and recruiters */}
              <Route path="/portal" element={<ProtectedRoute allowedRoles={portalRoles}><PortalDashboard /></ProtectedRoute>} />
              {/* Fix (D18): the candidate view requires a recruiter login */}
              <Route path="/recruiter/candidate/:userId" element={<ProtectedRoute allowedRoles={['Recruiter']}><CandidateEvaluationView /></ProtectedRoute>} />

              {/* Administrators */}
              <Route path="/admin" element={<ProtectedRoute allowedRoles={['Admin']}><AdminDashboard /></ProtectedRoute>} />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  );
}
