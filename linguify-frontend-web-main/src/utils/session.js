// The sign-in of THIS browser tab. Each tab keeps its own session (sessionStorage), so a learner, a teacher and a
// recruiter can be signed in side by side in different tabs of the same browser (demonstrations, pilot testing).
// localStorage keeps the most recent sign-in only so that a NEW tab (or a reopened browser) starts signed in as
// that account; once a tab has a session it keeps it, whatever another tab does.
const TOKEN = 'token';
const USER = 'user';

function read(store, key) {
  try { return store.getItem(key); } catch { return null; }
}
function write(store, key, value) {
  try { if (value == null) store.removeItem(key); else store.setItem(key, value); } catch { /* storage blocked */ }
}

// a new tab adopts the latest sign-in once
if (!read(sessionStorage, TOKEN) && read(localStorage, TOKEN)) {
  write(sessionStorage, TOKEN, read(localStorage, TOKEN));
  write(sessionStorage, USER, read(localStorage, USER));
}

export const getToken = () => read(sessionStorage, TOKEN);

export function getUser() {
  const raw = read(sessionStorage, USER);
  try { return raw ? JSON.parse(raw) : null; } catch { return null; }
}

export function saveSession(user, token) {
  write(sessionStorage, TOKEN, token);
  write(sessionStorage, USER, JSON.stringify(user));
  // the latest sign-in, for tabs opened from now on
  write(localStorage, TOKEN, token);
  write(localStorage, USER, JSON.stringify(user));
}

export function saveUser(user) {
  write(sessionStorage, USER, JSON.stringify(user));
  if (read(localStorage, TOKEN) === getToken()) write(localStorage, USER, JSON.stringify(user));
}

/** Ends this tab's session. The "latest sign-in" is cleared only if it is this same account, so signing out of
 *  the recruiter tab does not sign the learner tab out. */
export function clearSession() {
  const token = getToken();
  if (token && read(localStorage, TOKEN) === token) {
    write(localStorage, TOKEN, null);
    write(localStorage, USER, null);
  }
  write(sessionStorage, TOKEN, null);
  write(sessionStorage, USER, null);
}
