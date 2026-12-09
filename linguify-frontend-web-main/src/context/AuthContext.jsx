import React, { createContext, useState, useContext } from 'react';
import { getToken, getUser, saveSession, saveUser, clearSession } from '../utils/session';

const AuthContext = createContext();

// Each browser tab has its own sign-in (utils/session.js): a learner, a teacher and a recruiter can work side by
// side in different tabs, and signing out in one tab does not sign the others out.
export const AuthProvider = ({ children }) => {
  const [token, setToken] = useState(() => getToken());
  const [user, setUser] = useState(() => (getToken() ? getUser() : null));

  const saveAuthData = (nextUser, nextToken) => {
    saveSession(nextUser, nextToken);
    setToken(nextToken);
    setUser(nextUser);
  };

  const updateUser = (changes) => {
    const next = { ...(user || {}), ...changes };
    saveUser(next);
    setUser(next);
  };

  const logout = () => {
    // only this tab's session is removed; the language choice stays on this device
    clearSession();
    setToken(null);
    setUser(null);
    window.location.href = '/login';
  };

  return (
    <AuthContext.Provider value={{ user, token, saveAuthData, updateUser, logout, loading: false }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
