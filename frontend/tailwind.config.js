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
        /* ── Brand palette ── */
        brand: {
          DEFAULT: '#7c3aed',   // violet-700
          light:   '#a78bfa',   // violet-400
          dark:    '#5b21b6',   // violet-800
          glow:    '#8b5cf6',   // violet-500
        },
        accent: {
          cyan:    '#06b6d4',   // cyan-500
          blue:    '#3b82f6',   // blue-500
          pink:    '#ec4899',   // pink-500
          emerald: '#10b981',   // emerald-500
        },
        /* ── Surfaces ── */
        surface:  '#05081a',    // near-black space blue
        surface2: '#0d1130',    // slightly lighter
        card:     '#111827',    // gray-900
        card2:    '#1a2035',    // slightly elevated card
        border:   '#1e2d4a',    // subtle dark border
        border2:  '#2a3a5c',    // brighter border
        muted:    '#4b6080',    // muted text
        muted2:   '#6b82a8',    // slightly brighter muted
      },
      fontFamily: {
        sans:    ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
        display: ['Syne', 'Plus Jakarta Sans', 'sans-serif'],
        mono:    ['JetBrains Mono', 'Fira Code', 'monospace'],
      },
      backgroundImage: {
        'gradient-brand':   'linear-gradient(135deg, #7c3aed 0%, #06b6d4 100%)',
        'gradient-hero':    'linear-gradient(135deg, #a78bfa 0%, #7c3aed 40%, #06b6d4 100%)',
        'gradient-card':    'linear-gradient(145deg, rgba(17,24,39,0.9) 0%, rgba(13,17,48,0.95) 100%)',
        'gradient-glow':    'radial-gradient(ellipse at center, rgba(124,58,237,0.15) 0%, transparent 70%)',
        'grid-pattern':     'linear-gradient(rgba(124,58,237,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(124,58,237,0.03) 1px, transparent 1px)',
      },
      backgroundSize: {
        'grid': '60px 60px',
      },
      animation: {
        'spin-slow':       'spin 6s linear infinite',
        'spin-medium':     'spin 3s linear infinite',
        'pulse-glow':      'pulseGlow 3s ease-in-out infinite',
        'pulse-glow-cyan': 'pulseGlowCyan 3s ease-in-out infinite',
        'fade-in':         'fadeIn 0.7s ease-out forwards',
        'fade-in-up':      'fadeInUp 0.6s ease-out forwards',
        'slide-up':        'slideUp 0.5s ease-out forwards',
        'float':           'float 6s ease-in-out infinite',
        'float-delayed':   'float 6s ease-in-out 2s infinite',
        'gradient-shift':  'gradientShift 8s ease infinite',
        'shimmer':         'shimmer 2.5s linear infinite',
        'border-glow':     'borderGlow 3s ease-in-out infinite',
        'scan-line':       'scanLine 4s linear infinite',
      },
      keyframes: {
        pulseGlow: {
          '0%, 100%': { boxShadow: '0 0 15px rgba(124,58,237,0.3), 0 0 30px rgba(124,58,237,0.1)' },
          '50%':      { boxShadow: '0 0 30px rgba(124,58,237,0.6), 0 0 60px rgba(124,58,237,0.2)' },
        },
        pulseGlowCyan: {
          '0%, 100%': { boxShadow: '0 0 15px rgba(6,182,212,0.3)' },
          '50%':      { boxShadow: '0 0 35px rgba(6,182,212,0.6)' },
        },
        fadeIn: {
          from: { opacity: '0' },
          to:   { opacity: '1' },
        },
        fadeInUp: {
          from: { opacity: '0', transform: 'translateY(24px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        slideUp: {
          from: { opacity: '0', transform: 'translateY(16px)' },
          to:   { opacity: '1', transform: 'translateY(0)' },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%':      { transform: 'translateY(-20px)' },
        },
        gradientShift: {
          '0%, 100%': { backgroundPosition: '0% 50%' },
          '50%':      { backgroundPosition: '100% 50%' },
        },
        shimmer: {
          '0%':   { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        borderGlow: {
          '0%, 100%': { opacity: '0.5' },
          '50%':      { opacity: '1' },
        },
        scanLine: {
          '0%':   { transform: 'translateY(-100%)' },
          '100%': { transform: 'translateY(800%)' },
        },
      },
      boxShadow: {
        'brand':      '0 0 20px rgba(124,58,237,0.4)',
        'brand-lg':   '0 0 40px rgba(124,58,237,0.3), 0 20px 60px rgba(0,0,0,0.5)',
        'cyan':       '0 0 20px rgba(6,182,212,0.4)',
        'card':       '0 4px 24px rgba(0,0,0,0.4), 0 1px 0 rgba(255,255,255,0.03)',
        'card-hover': '0 8px 40px rgba(0,0,0,0.5), 0 0 0 1px rgba(124,58,237,0.2)',
        'glow-sm':    '0 0 10px rgba(124,58,237,0.5)',
        'input':      '0 0 0 1px rgba(124,58,237,0.3), 0 4px 20px rgba(0,0,0,0.3)',
        'input-focus':'0 0 0 2px rgba(124,58,237,0.5), 0 0 30px rgba(124,58,237,0.15)',
      },
      borderRadius: {
        'xl2': '1rem',
        'xl3': '1.5rem',
      },
    },
  },
  plugins: [],
}
