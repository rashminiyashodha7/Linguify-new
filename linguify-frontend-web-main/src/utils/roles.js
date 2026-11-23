// Account roles and where each one belongs after signing in
export const LEARNER_ROLES = ['School Student', 'University Student', 'Working Professional', 'student'];
export const STAFF_ROLES = ['Teacher', 'Recruiter'];

export const roleKind = (role) => {
  const r = (role || '').toLowerCase();
  if (r === 'admin') return 'admin';
  if (r === 'teacher') return 'teacher';
  if (r === 'recruiter') return 'recruiter';
  return 'learner';
};

export const homeFor = (role) => ({ admin: '/admin', teacher: '/portal', recruiter: '/portal' }[roleKind(role)] || '/dashboard');
