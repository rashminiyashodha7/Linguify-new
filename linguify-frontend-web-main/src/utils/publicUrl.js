import { useEffect, useState } from 'react';
import { fetchSiteConfig } from '../api/portal';

// The public web address of this Linguify (portal .env PUBLIC_WEB_URL). Links that leave Linguify (LinkedIn,
// CVs, e-mails) use it instead of the address in the browser, which may be 127.0.0.1 or a private network
// address that LinkedIn refuses as "invalid URL". Asked once and shared.
let pending = null;

export function loadSiteConfig() {
  if (!pending) {
    pending = fetchSiteConfig().then((r) => r.data)
      .catch(() => ({ public_url: window.location.origin, public: false }));
  }
  return pending;
}

export default function usePublicUrl() {
  const [cfg, setCfg] = useState({ public_url: window.location.origin, public: null });
  useEffect(() => { let alive = true; loadSiteConfig().then((c) => alive && setCfg(c)); return () => { alive = false; }; }, []);
  return cfg;
}
