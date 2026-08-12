import { createContext, useContext, useEffect, useMemo, useState } from 'react'

const ThemeContext = createContext(null)
const THEME_KEY = 'insightforge-theme-preference'

const preference = () => localStorage.getItem(THEME_KEY) || 'system'
const resolveTheme = (value) => value === 'system'
  ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
  : value

export function ThemeProvider({ children }) {
  const [mode, setMode] = useState(preference)
  const [theme, setTheme] = useState(() => resolveTheme(preference()))

  useEffect(() => {
    const query = window.matchMedia('(prefers-color-scheme: dark)')
    const update = () => setTheme(resolveTheme(mode))
    update()
    if (mode === 'system') query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [mode])
  useEffect(() => {
    document.documentElement.dataset.theme = theme
    document.documentElement.style.colorScheme = theme
    localStorage.setItem(THEME_KEY, mode)
  }, [theme, mode])

  const value = useMemo(() => ({
    theme, preference: mode, setPreference: setMode,
    toggleTheme: () => setMode(theme === 'dark' ? 'light' : 'dark'),
  }), [theme, mode])
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
}

// This hook intentionally shares the provider module so theme state stays colocated.
// eslint-disable-next-line react-refresh/only-export-components
export function useTheme() {
  const context = useContext(ThemeContext)
  if (!context) throw new Error('useTheme must be used within ThemeProvider')
  return context
}
