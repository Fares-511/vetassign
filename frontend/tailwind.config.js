/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      boxShadow: {
        xs: '0 1px 2px 0 rgb(0 0 0 / 0.04)',
        card: '0 4px 20px -2px rgb(15 23 42 / 0.06)',
        'card-hover': '0 12px 28px -6px rgb(15 118 110 / 0.14)',
        '3d-card':
          '0 10px 30px -10px rgb(15 23 42 / 0.10), 0 4px 10px -4px rgb(15 118 110 / 0.08), inset 0 1px 0 0 rgb(255 255 255 / 0.7)',
        '3d-card-dark':
          '0 14px 36px -10px rgb(0 0 0 / 0.55), 0 4px 12px -4px rgb(20 184 166 / 0.10), inset 0 1px 0 0 rgb(255 255 255 / 0.08)',
        '3d-hover':
          '0 20px 38px -12px rgb(15 118 110 / 0.22), 0 8px 16px -6px rgb(15 23 42 / 0.10)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(12px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'step-3d-in': {
          '0%': {
            opacity: '0',
            transform: 'perspective(1200px) translateY(16px) rotateX(4deg) scale(0.985)',
          },
          '100%': {
            opacity: '1',
            transform: 'perspective(1200px) translateY(0) rotateX(0deg) scale(1)',
          },
        },
        'scale-in': {
          '0%': { opacity: '0', transform: 'scale(0.95)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
        'slide-down': {
          '0%': { opacity: '0', transform: 'translateY(-6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'flash-ring': {
          '0%': { boxShadow: '0 0 0 0 rgba(15, 118, 110, 0.45)' },
          '100%': { boxShadow: '0 0 0 10px rgba(15, 118, 110, 0)' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.38s cubic-bezier(0.16, 1, 0.3, 1) both',
        'step-3d-in': 'step-3d-in 0.48s cubic-bezier(0.16, 1, 0.3, 1) both',
        'scale-in': 'scale-in 0.25s cubic-bezier(0.16, 1, 0.3, 1) both',
        'slide-down': 'slide-down 0.24s cubic-bezier(0.16, 1, 0.3, 1) both',
        shimmer: 'shimmer 2.2s linear infinite',
        'flash-ring': 'flash-ring 0.65s ease-out',
      },
    },
  },
  plugins: [],
}
