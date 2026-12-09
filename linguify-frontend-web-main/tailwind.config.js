/** @type {import('tailwindcss').Config} */
export default {
    // dark theme: the class "dark" on <html> (Settings > Appearance); see src/theme-dark.css
    darkMode: 'class',
    content: [
      "./index.html",
      "./src/**/*.{js,ts,jsx,tsx}",
    ],
    theme: {
      extend: {
        screens: { '3xl': '1920px' },
        colors: {
          // Linguify brand: indigo with a violet accent; ink for text
          brand: {
            50: '#eef2ff', 100: '#e0e7ff', 200: '#c7d2fe', 300: '#a5b4fc', 400: '#818cf8',
            500: '#6366f1', 600: '#4f46e5', 700: '#4338ca', 800: '#3730a3', 900: '#312e81', 950: '#1e1b4b',
          },
          accent: { 50: '#f5f3ff', 100: '#ede9fe', 200: '#ddd6fe', 300: '#c4b5fd', 400: '#a78bfa', 500: '#8b5cf6',
                    600: '#7c3aed', 700: '#6d28d9' },
          ink: { 950: '#0b1020', 900: '#0f172a', 700: '#334155', 500: '#64748b', 300: '#cbd5e1' },
          surface: { DEFAULT: '#f6f7fb', 2: '#eef0f7' },
        },
        fontFamily: {
          // Latin, Sinhala and Tamil scripts in one stack, so mixed-language text renders consistently
          sans: ['Inter', '"Noto Sans Sinhala"', '"Noto Sans Tamil"', 'system-ui', '-apple-system', '"Segoe UI"',
                 'Roboto', 'sans-serif'],
          display: ['"Plus Jakarta Sans"', 'Inter', '"Noto Sans Sinhala"', '"Noto Sans Tamil"', 'system-ui', 'sans-serif'],
        },
        boxShadow: {
          soft: '0 1px 2px rgba(15,23,42,.04), 0 8px 24px -12px rgba(15,23,42,.12)',
          card: '0 1px 2px rgba(15,23,42,.05)',
          lift: '0 24px 48px -22px rgba(67,56,202,.45)',
          glow: '0 0 0 1px rgba(99,102,241,.15), 0 18px 40px -16px rgba(99,102,241,.45)',
          inset: 'inset 0 1px 0 rgba(255,255,255,.25)',
        },
        backgroundImage: {
          'brand-gradient': 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)',
          'brand-deep': 'linear-gradient(135deg, #1e1b4b 0%, #312e81 45%, #6d28d9 100%)',
          'aurora': 'radial-gradient(60rem 30rem at 85% -10%, rgba(129,140,248,.28), transparent 60%), radial-gradient(45rem 28rem at -5% 0%, rgba(167,139,250,.22), transparent 60%)',
          'dots': 'radial-gradient(rgba(99,102,241,.18) 1px, transparent 1px)',
          'grid-lines': 'linear-gradient(rgba(99,102,241,.07) 1px, transparent 1px), linear-gradient(90deg, rgba(99,102,241,.07) 1px, transparent 1px)',
          // overlays that keep text readable on photographs, in the brand's indigo/violet
          'photo-scrim': 'linear-gradient(90deg, rgba(30,27,75,.97) 0%, rgba(30,27,75,.9) 38%, rgba(49,46,129,.55) 68%, rgba(109,40,217,.25) 100%)',
          'photo-fade': 'linear-gradient(to top, rgba(15,13,45,.88) 0%, rgba(30,27,75,.45) 45%, rgba(30,27,75,0) 75%)',
          'photo-deep': 'linear-gradient(135deg, rgba(30,27,75,.93) 0%, rgba(49,46,129,.86) 50%, rgba(109,40,217,.78) 100%)',
        },
        backgroundSize: { 'dots': '18px 18px', 'grid-lines': '36px 36px' },
        keyframes: {
          'fade-up': { '0%': { opacity: 0, transform: 'translateY(8px)' }, '100%': { opacity: 1, transform: 'none' } },
          float: { '0%,100%': { transform: 'translateY(0)' }, '50%': { transform: 'translateY(-8px)' } },
          bell: { '0%,100%': { transform: 'rotate(0)' }, '20%': { transform: 'rotate(14deg)' }, '40%': { transform: 'rotate(-12deg)' }, '60%': { transform: 'rotate(8deg)' }, '80%': { transform: 'rotate(-4deg)' } },
          pop: { '0%': { transform: 'scale(.6)', opacity: 0 }, '60%': { transform: 'scale(1.08)', opacity: 1 }, '100%': { transform: 'scale(1)' } },
          'slide-in': { '0%': { transform: 'translateX(-12px)', opacity: 0 }, '100%': { transform: 'none', opacity: 1 } },
          confetti: { '0%': { transform: 'translateY(0) rotate(0)', opacity: 1 }, '100%': { transform: 'translateY(120px) rotate(540deg)', opacity: 0 } },
          wave: { '0%,100%': { transform: 'scaleY(.45)' }, '50%': { transform: 'scaleY(1)' } },
          shimmer: { '0%': { backgroundPosition: '-400px 0' }, '100%': { backgroundPosition: '400px 0' } },
        },
        animation: {
          // "backwards", not "both": a transform animation that stays in effect makes the element the containing
          // block of every position:fixed child, so dialogs opened inside the page were placed too low
          'fade-up': 'fade-up .45s ease-out backwards',
          float: 'float 6s ease-in-out infinite',
          pop: 'pop .5s cubic-bezier(.2,.9,.3,1.2) backwards',
          'slide-in': 'slide-in .4s ease-out backwards',
          wave: 'wave 1.2s ease-in-out infinite',
          shimmer: 'shimmer 1.6s linear infinite',
        },
      },
    },
    plugins: [],
  }
