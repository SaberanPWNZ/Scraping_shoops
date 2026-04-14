/** @type {import('tailwindcss').Config} */
export default {
  content: ['./src/**/*.{html,js,svelte,ts}'],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#f5f3ff',
          100: '#ede9fe',
          200: '#ddd6fe',
          300: '#c4b5fd',
          400: '#a78bfa',
          500: '#8b5cf6',
          600: '#7c3aed',
          700: '#6d28d9',
          800: '#5b21b6',
          900: '#4c1d95',
        },
        surface: {
          950: '#0a0a0f',
          900: '#0f0f1a',
          800: '#14141f',
          700: '#1a1a2e',
        },
      },
      keyframes: {
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(24px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'glow-pulse': {
          '0%, 100%': { boxShadow: '0 0 20px 0 rgba(124,58,237,0.3)' },
          '50%': { boxShadow: '0 0 40px 4px rgba(124,58,237,0.6)' },
        },
        'gradient-shift': {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%': { backgroundPosition: '100% 50%' },
        },
        shake: {
          '0%, 100%': { transform: 'translateX(0)' },
          '15%': { transform: 'translateX(-6px)' },
          '45%': { transform: 'translateX(6px)' },
          '75%': { transform: 'translateX(-4px)' },
        },
        'progress-indeterminate': {
          '0%': { transform: 'translateX(-100%)' },
          '100%': { transform: 'translateX(400%)' },
        },
      },
      animation: {
        shimmer: 'shimmer 2s infinite linear',
        'fade-up': 'fade-up 0.5s ease forwards',
        'fade-in': 'fade-in 0.4s ease forwards',
        'glow-pulse': 'glow-pulse 3s ease-in-out infinite',
        'gradient-shift': 'gradient-shift 6s ease infinite',
        shake: 'shake 0.4s ease',
        'progress-indeterminate': 'progress-indeterminate 1.4s ease infinite',
      },
      backgroundSize: {
        '200%': '200% 200%',
        '400%': '400% auto',
      },
      boxShadow: {
        glow: '0 0 24px 2px rgba(124,58,237,0.35)',
        'glow-lg': '0 0 48px 8px rgba(124,58,237,0.4)',
        'glow-sm': '0 0 12px 1px rgba(124,58,237,0.25)',
      },
    },
  },
  plugins: [],
}
