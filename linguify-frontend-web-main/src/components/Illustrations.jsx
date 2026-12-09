import React from 'react';

/** Decorative illustrations (inline SVG, no image files): speaking, levels, feedback. All are aria-hidden. */

// A live voice waveform (animated bars); used in the hero and while recording
export function Waveform({ bars = 28, className = 'h-16', color = 'bg-white/90', animated = true }) {
  const heights = Array.from({ length: bars }, (_, i) => 30 + Math.round(60 * Math.abs(Math.sin(i * 0.9) * Math.cos(i * 0.35))));
  return (
    <div className={`flex items-center gap-[3px] ${className}`} aria-hidden="true">
      {heights.map((h, i) => (
        <span key={i} className={`w-[4px] rounded-full ${color} ${animated ? 'animate-wave origin-center' : ''}`}
          style={{ height: `${h}%`, animationDelay: `${(i % 9) * 0.11}s` }} />
      ))}
    </div>
  );
}

// The hero scene: a speaking bubble with a waveform, the CEFR ladder and floating feedback chips
export function SpeakingScene({ className = '' }) {
  return (
    <svg viewBox="0 0 520 420" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="ss-a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#6366f1" /><stop offset="1" stopColor="#8b5cf6" /></linearGradient>
        <linearGradient id="ss-b" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stopColor="#c7d2fe" /><stop offset="1" stopColor="#6366f1" /></linearGradient>
        <filter id="ss-s" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="14" stdDeviation="16" floodColor="#312e81" floodOpacity=".18" /></filter>
      </defs>
      <circle className="ill-soft" cx="380" cy="90" r="70" fill="#eef2ff" />
      <circle className="ill-soft" cx="90" cy="330" r="54" fill="#f5f3ff" />
      {/* CEFR ladder */}
      {['A1', 'A2', 'B1', 'B2', 'C1', 'C2'].map((l, i) => (
        <g key={l} transform={`translate(${300 + i * 34}, ${360 - i * 34})`}>
          <rect width="30" height={30 + i * 34} y="0" rx="7" fill={i === 3 ? 'url(#ss-a)' : 'url(#ss-b)'} opacity={i === 3 ? 1 : 0.35 + i * 0.07} />
          <text x="15" y="-6" textAnchor="middle" fontSize="11" fontWeight="700" fill={i === 3 ? '#4338ca' : '#94a3b8'}>{l}</text>
        </g>
      ))}
      {/* speech bubble with waveform */}
      <g filter="url(#ss-s)">
        <path d="M40 70h210a22 22 0 0 1 22 22v86a22 22 0 0 1-22 22H120l-38 30v-30H40a22 22 0 0 1-22-22V92a22 22 0 0 1 22-22z" fill="url(#ss-a)" />
      </g>
      {Array.from({ length: 22 }, (_, i) => {
        const h = 14 + 46 * Math.abs(Math.sin(i * 0.8) * Math.cos(i * 0.3));
        return <rect key={i} x={50 + i * 9.6} y={135 - h / 2} width="5" height={h} rx="2.5" fill="#fff" opacity=".92" />;
      })}
      {/* feedback chips */}
      <g filter="url(#ss-s)">
        <rect x="34" y="250" width="200" height="46" rx="14" fill="#fff" />
        <circle cx="58" cy="273" r="11" fill="#d1fae5" /><path d="M53 273l4 4 7-8" stroke="#059669" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        <rect x="78" y="264" width="120" height="7" rx="3.5" fill="#e2e8f0" /><rect x="78" y="277" width="80" height="7" rx="3.5" fill="#eef2ff" />
      </g>
      <g filter="url(#ss-s)">
        <rect x="320" y="150" width="170" height="46" rx="14" fill="#fff" />
        <text x="336" y="170" fontSize="11" fill="#b91c1c" textDecoration="line-through">has went</text>
        <text x="336" y="186" fontSize="12" fontWeight="700" fill="#047857">has gone</text>
        <rect x="420" y="163" width="56" height="20" rx="10" fill="#eef2ff" /><text x="448" y="177" textAnchor="middle" fontSize="10" fontWeight="700" fill="#4338ca">B2</text>
      </g>
    </svg>
  );
}

// Empty state: a microphone in soft circles
export function EmptyMic({ className = 'h-32 w-32' }) {
  return (
    <svg viewBox="0 0 160 160" className={className} aria-hidden="true">
      <defs><linearGradient id="em-a" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#6366f1" /><stop offset="1" stopColor="#8b5cf6" /></linearGradient></defs>
      <circle cx="80" cy="80" r="78" fill="#eef2ff" />
      <circle cx="80" cy="80" r="56" fill="#e0e7ff" />
      <rect x="62" y="38" width="36" height="58" rx="18" fill="url(#em-a)" />
      <path d="M50 78a30 30 0 0 0 60 0" stroke="#4f46e5" strokeWidth="6" fill="none" strokeLinecap="round" />
      <path d="M80 108v16M66 126h28" stroke="#4f46e5" strokeWidth="6" strokeLinecap="round" />
      <circle cx="122" cy="44" r="6" fill="#a78bfa" /><circle cx="36" cy="60" r="4" fill="#818cf8" /><circle cx="128" cy="112" r="4" fill="#c4b5fd" />
    </svg>
  );
}

// A subtle pattern of sound rings for banners (absolute, behind content)
export function BannerPattern({ className = '' }) {
  return (
    <svg className={`pointer-events-none absolute inset-0 h-full w-full ${className}`} aria-hidden="true" preserveAspectRatio="xMidYMid slice" viewBox="0 0 800 200">
      {[60, 110, 160, 210, 260].map((r) => <circle key={r} cx="720" cy="40" r={r} fill="none" stroke="white" strokeOpacity=".09" strokeWidth="1.5" />)}
      {Array.from({ length: 40 }, (_, i) => {
        const h = 8 + 34 * Math.abs(Math.sin(i * 0.7));
        return <rect key={i} x={430 + i * 9} y={170 - h} width="4" height={h} rx="2" fill="white" fillOpacity=".08" />;
      })}
    </svg>
  );
}

// Sign-in panel: stacked result cards over a glowing level ring
export function AuthScene({ className = '' }) {
  return (
    <svg viewBox="0 0 420 300" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="au-r" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#a5b4fc" /><stop offset="1" stopColor="#f0abfc" /></linearGradient>
      </defs>
      <circle cx="210" cy="150" r="118" fill="none" stroke="white" strokeOpacity=".12" strokeWidth="18" />
      <circle cx="210" cy="150" r="118" fill="none" stroke="url(#au-r)" strokeWidth="18" strokeLinecap="round" strokeDasharray="520 742" transform="rotate(-90 210 150)" />
      <text x="210" y="148" textAnchor="middle" fontSize="54" fontWeight="800" fill="#fff">6.5</text>
      <text x="210" y="178" textAnchor="middle" fontSize="15" fontWeight="700" fill="#c7d2fe">CEFR B2</text>
      <g opacity=".95">
        <rect x="8" y="40" width="120" height="44" rx="12" fill="white" fillOpacity=".12" stroke="white" strokeOpacity=".2" />
        <text x="22" y="59" fontSize="10" fill="#c7d2fe">Fluency</text><text x="22" y="75" fontSize="14" fontWeight="700" fill="#fff">6.5 ↑</text>
        <rect x="312" y="222" width="100" height="44" rx="12" fill="white" fillOpacity=".12" stroke="white" strokeOpacity=".2" />
        <text x="324" y="241" fontSize="10" fill="#c7d2fe">Vocabulary</text><text x="324" y="257" fontSize="14" fontWeight="700" fill="#fff">7.0</text>
      </g>
    </svg>
  );
}
