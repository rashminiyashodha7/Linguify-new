import React, { useState } from 'react';

const IDENTITY = import.meta.env.VITE_IDENTITY_URL;
const GRADIENTS = ['from-brand-500 to-accent-500', 'from-sky-500 to-indigo-500', 'from-emerald-500 to-teal-500',
                   'from-amber-500 to-orange-500', 'from-rose-500 to-pink-500', 'from-violet-500 to-fuchsia-500'];

export function initials(user) {
  const source = user?.full_name || user?.username || user?.email || '?';
  return source.split(/[\s@._]+/).filter(Boolean).slice(0, 2).map((s) => s[0].toUpperCase()).join('');
}

export const avatarUrl = (user) => (user?.id && user?.avatar_version ? `${IDENTITY}/avatar/${user.id}?v=${user.avatar_version}` : null);

/** The user's photo, or their initials on a colour that stays the same for each person. */
export default function Avatar({ user, size = 36, ring = false, className = '' }) {
  const [failed, setFailed] = useState(false);
  const url = avatarUrl(user);
  const grad = GRADIENTS[[...(user?.id || user?.email || 'x')].reduce((a, c) => a + c.charCodeAt(0), 0) % GRADIENTS.length];
  const style = { width: size, height: size, fontSize: Math.max(10, Math.round(size * 0.38)) };
  const ringCls = ring ? 'ring-2 ring-white shadow-md' : '';
  if (url && !failed) {
    return <img src={url} alt="" width={size} height={size} style={style} onError={() => setFailed(true)}
      className={`shrink-0 rounded-full object-cover bg-slate-100 ${ringCls} ${className}`} />;
  }
  return (
    <span aria-hidden="true" style={style}
      className={`grid shrink-0 place-items-center rounded-full bg-gradient-to-br ${grad} font-bold text-white ${ringCls} ${className}`}>
      {initials(user)}
    </span>
  );
}
