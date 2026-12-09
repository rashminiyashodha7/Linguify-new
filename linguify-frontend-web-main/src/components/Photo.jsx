import React, { useState } from 'react';

/**
 * A photograph from the image library (src/assets/images/index.js).
 * Fills its box (object-cover) and keeps the subject in view with the photo's `focus` point.
 * Shows a soft brand-tinted placeholder until the file has loaded, then fades in.
 * Decorative photos (behind text) pass `decorative`, so screen readers skip them.
 */
export default function Photo({ img, className = '', decorative = false, eager = false, focus, rounded = '' }) {
  const [loaded, setLoaded] = useState(false);
  if (!img) return null;
  return (
    <span className={`photo-frame block overflow-hidden bg-brand-100/60 dark:bg-[#17213a] ${rounded} ${className}`}>
      <img
        src={img.src}
        alt={decorative ? '' : img.alt}
        aria-hidden={decorative || undefined}
        loading={eager ? 'eager' : 'lazy'}
        decoding="async"
        fetchpriority={eager ? 'high' : undefined}
        onLoad={() => setLoaded(true)}
        onError={() => setLoaded(true)}
        ref={(el) => { if (el && el.complete && el.naturalWidth && !loaded) setLoaded(true); }}
        style={{ objectPosition: focus || img.focus || '50% 50%' }}
        className={`h-full w-full object-cover transition-opacity duration-500 ${loaded ? 'opacity-100' : 'opacity-0'}`}
      />
    </span>
  );
}
