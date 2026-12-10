import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { I18nProvider } from './i18n';
import { ThemeProvider } from './context/ThemeContext';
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
const DemoCheckout = lazy(() => import('./features/billing/DemoCheckout'));
const LegalPage = lazy(() => import('./features/legal/LegalPage'));
const About = lazy(() => import('./features/site/About'));
const Contact = lazy(() => import('./features/site/Contact'));
const ImageCredits = lazy(() => import('./features/legal/ImageCredits'));
const ForgotPassword = lazy(() => import('./features/auth/ForgotPassword'));
const GoalSetup = lazy(() => import('./features/learner/GoalSetup'));
const PublicProfile = lazy(() => import('./features/public/PublicProfile'));
const SessionReportPage = lazy(() => import('./features/reports/SessionReport'));
const VerifyCredential = lazy(() => import('./features/public/VerifyCredential'));
const Settings = lazy(() => import('./features/settings/Settings'));
const MyClasses = lazy(() => import('./features/learner/MyClasses'));

const Spinner = () => (
  <div className="min-h-screen bg-surface grid place-items-center">
    <div className="h-12 w-12 animate-spin rounded-full border-4 border-brand-100 border-t-brand-600" />
  </div>
);

// Sign-up is for visitors only: someone already signed in has an account (one e-mail, one account type), so they are
// taken to their own home instead of being able to start a second registration from the same session
const GuestOnly = ({ children }) => {
  const { user, token, loading } = useAuth();
  if (loading) return <Spinner />;
  if (token && user) return <Navigate to={homeFor(user.role)} replace />;
  return children;
};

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
    <ThemeProvider>
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<Spinner />}>
            <Routes>
              {/* Public */}
              <Route path="/" element={<Landing />} />
              <Route path="/register" element={<GuestOnly><Register /></GuestOnly>} />
              <Route path="/login" element={<Login />} />
              <Route path="/forgot-password" element={<ForgotPassword />} />
              <Route path="/pricing" element={<Pricing />} />
              <Route path="/privacy" element={<LegalPage kind="privacy" />} />
              <Route path="/terms" element={<LegalPage kind="terms" />} />
              <Route path="/credits" element={<ImageCredits />} />
              <Route path="/about" element={<About />} />
              <Route path="/contact" element={<Contact />} />
              <Route path="/p/:token" element={<PublicProfile />} />
              <Route path="/verify" element={<VerifyCredential />} />
              <Route path="/verify/:code" element={<VerifyCredential />} />
              <Route path="/p/:token/report/:sessionId" element={<SessionReportPage mode="public" />} />
              <Route path="/billing/return" element={<ProtectedRoute><BillingReturn /></ProtectedRoute>} />
              <Route path="/billing/checkout" element={<ProtectedRoute><DemoCheckout /></ProtectedRoute>} />

              {/* Learners */}
              <Route path="/dashboard" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><Dashboard /></ProtectedRoute>} />
              <Route path="/speaking-room" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><SpeakingRoom /></ProtectedRoute>} />
              <Route path="/goal" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><GoalSetup /></ProtectedRoute>} />
              <Route path="/report/:sessionId" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><SessionReportPage mode="learner" /></ProtectedRoute>} />
              {/* every learner type: classes joined, messages with teachers, reviews asked for */}
              <Route path="/classes" element={<ProtectedRoute allowedRoles={LEARNER_ROLES}><MyClasses /></ProtectedRoute>} />

              {/* Teachers and recruiters */}
              <Route path="/portal" element={<ProtectedRoute allowedRoles={portalRoles}><PortalDashboard /></ProtectedRoute>} />
              {/* Fix (D18): the candidate view requires a recruiter login */}
              <Route path="/recruiter/candidate/:userId" element={<ProtectedRoute allowedRoles={['Recruiter']}><CandidateEvaluationView /></ProtectedRoute>} />
              <Route path="/recruiter/candidate/:userId/report/:sessionId" element={<ProtectedRoute allowedRoles={['Recruiter']}><SessionReportPage mode="recruiter" /></ProtectedRoute>} />

              {/* Every signed-in role: profile, security, e-mail, privacy, data */}
              <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
              <Route path="/settings/:tab" element={<ProtectedRoute><Settings /></ProtectedRoute>} />

              {/* Administrators */}
              <Route path="/admin" element={<ProtectedRoute allowedRoles={['Admin']}><AdminDashboard /></ProtectedRoute>} />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
    </ThemeProvider>
  );
}
