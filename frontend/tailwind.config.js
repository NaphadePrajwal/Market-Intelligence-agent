/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{js,jsx,ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: '#6366f1',
          light:   '#818cf8',
          dark:    '#4f46e5',
        },
        surface: '#0f172a',
        card:    '#1e293b',
        border:  '#334155',
        muted:   '#64748b',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      animation: {
        'spin-slow':  'spin 3s linear infinite',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
        'fade-in':    'fadeIn 0.6s ease-out forwards',
        'slide-up':   'slideUp 0.5s ease-out forwards',
      },
      keyframes: {
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 10px rgba(99,102,241,0.3)' },
          '50%':      { boxShadow: '0 0 30px rgba(99,102,241,0.7)' },
        },
        fadeIn: {
          from: { opacity: '0' },
          to:   { opacity: '1' },
        },
        slideUp: {
          from: { opacity: '0', transform: 'translateY(16px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
      },
      typography: (theme) => ({
        invert: {
          css: {
            '--tw-prose-body':         theme('colors.slate[300]'),
            '--tw-prose-headings':     theme('colors.white'),
            '--tw-prose-lead':         theme('colors.slate[400]'),
            '--tw-prose-links':        theme('colors.brand.light'),
            '--tw-prose-bold':         theme('colors.white'),
            '--tw-prose-counters':     theme('colors.slate[400]'),
            '--tw-prose-bullets':      theme('colors.brand.light'),
            '--tw-prose-hr':           theme('colors.border'),
            '--tw-prose-quotes':       theme('colors.slate[300]'),
            '--tw-prose-quote-borders':theme('colors.brand.DEFAULT'),
            '--tw-prose-captions':     theme('colors.slate[400]'),
            '--tw-prose-code':         theme('colors.brand.light'),
            '--tw-prose-pre-code':     theme('colors.slate[200]'),
            '--tw-prose-pre-bg':       '#0d1117',
            '--tw-prose-th-borders':   theme('colors.border'),
            '--tw-prose-td-borders':   theme('colors.border'),
          },
        },
      }),
    },
  },
  plugins: [],
}
