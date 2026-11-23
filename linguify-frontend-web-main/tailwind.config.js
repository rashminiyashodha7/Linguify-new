/** @type {import('tailwindcss').Config} */
export default {
    content: [
      "./index.html",
      "./src/**/*.{js,ts,jsx,tsx}",
    ],
    theme: {
      extend: {
        colors: {
          // Linguify brand: indigo with a violet accent; ink for text
          brand: {
            50: '#eef2ff', 100: '#e0e7ff', 200: '#c7d2fe', 300: '#a5b4fc', 400: '#818cf8',
            500: '#6366f1', 600: '#4f46e5', 700: '#4338ca', 800: '#3730a3', 900: '#312e81', 950: '#1e1b4b',
          },
          accent: { 400: '#a78bfa', 500: '#8b5cf6', 600: '#7c3aed' },
          ink: { 900: '#0f172a', 700: '#334155', 500: '#64748b', 300: '#cbd5e1' },
        },
        fontFamily: {
          // Latin, Sinhala and Tamil scripts in one stack, so mixed-language text renders consistently
          sans: ['Inter', '"Noto Sans Sinhala"', '"Noto Sans Tamil"', 'system-ui', '-apple-system', '"Segoe UI"',
                 'Roboto', 'sans-serif'],
        },
        boxShadow: {
          soft: '0 1px 2px rgba(15,23,42,.04), 0 8px 24px -12px rgba(15,23,42,.12)',
          lift: '0 20px 45px -20px rgba(67,56,202,.35)',
        },
        backgroundImage: {
          'brand-gradient': 'linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%)',
        },
      },
    },
    plugins: [],
  }
