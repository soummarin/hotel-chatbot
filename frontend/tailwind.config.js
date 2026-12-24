/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        gold: {
          400: 'rgb(var(--theme-primary-light-rgb) / <alpha-value>)',
          500: 'rgb(var(--theme-primary-rgb) / <alpha-value>)',
          600: 'rgb(var(--theme-primary-dark-rgb) / <alpha-value>)',
        },
        dark: {
          900: 'rgb(var(--theme-bg-rgb) / <alpha-value>)',
          800: 'rgb(var(--theme-surface-rgb) / <alpha-value>)',
          700: 'rgb(var(--theme-surface-elevated-rgb) / <alpha-value>)',
          600: '#1A1A1A',
        },
        ink: {
          primary: 'rgb(var(--theme-text-rgb) / <alpha-value>)',
          muted: 'rgb(var(--theme-muted-rgb) / <alpha-value>)',
          contrast: 'rgb(var(--theme-user-bubble-text-rgb) / <alpha-value>)',
        },
      },
      fontFamily: {
        sans: ['var(--font-body, Inter)', 'Noto Sans Arabic', 'system-ui', 'sans-serif'],
        serif: ['var(--font-heading, Playfair Display)', 'Noto Sans Arabic', 'Georgia', 'serif'],
      },
      animation: {
        'float': 'float 6s ease-in-out infinite',
        'pulse-slow': 'pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite',
      },
      keyframes: {
        float: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-10px)' },
        },
      },
    },
  },
  plugins: [],
};
