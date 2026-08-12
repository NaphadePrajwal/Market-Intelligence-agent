import { useEffect, useRef, useState } from 'react'
import { BarChart3, Bell, Bot, ChevronDown, CircleHelp, ClipboardCheck, Command, FileOutput, FileText, LayoutDashboard, Menu, Moon, PanelLeftClose, PanelLeftOpen, Plus, Search, Settings, Sparkles, Sun, X, Zap } from 'lucide-react'
import { useTheme } from './ThemeProvider'

const navGroups = [
  { label: 'Workspace', items: [
    { id: 'dashboard', label: 'Research', icon: Sparkles }, { id: 'reviews', label: 'Review queue', icon: ClipboardCheck },
    { id: 'documents', label: 'Documents', icon: FileText }, { id: 'analytics', label: 'Analytics', icon: BarChart3 },
  ] },
  { label: 'Automate', items: [
    { id: 'templates', label: 'Templates', icon: LayoutDashboard }, { id: 'scheduler', label: 'Schedules', icon: Bot },
    { id: 'export', label: 'Exports', icon: FileOutput },
  ] },
]
const pageMeta = {
  dashboard: ['Research', 'Run and monitor autonomous market research.'], reviews: ['Review queue', 'Review reports that need human oversight.'],
  documents: ['Documents', 'Manage source material for your research workspace.'], analytics: ['Analytics', 'Understand workflow quality and system performance.'],
  templates: ['Templates', 'Build reusable research playbooks.'], scheduler: ['Schedules', 'Schedule recurring research workflows.'],
  export: ['Exports', 'Track and retrieve generated deliverables.'],
}

export default function AppShell({ activeTab, onNavigate, onNewResearch, workflowActive, children }) {
  const { theme, preference, setPreference, toggleTheme } = useTheme()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('insightforge-sidebar') === 'collapsed')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [searchOpen, setSearchOpen] = useState(false)
  const [notificationsOpen, setNotificationsOpen] = useState(false)
  const [query, setQuery] = useState('')
  const searchRef = useRef(null)
  const [title, description] = pageMeta[activeTab] || pageMeta.dashboard
  useEffect(() => localStorage.setItem('insightforge-sidebar', collapsed ? 'collapsed' : 'expanded'), [collapsed])
  useEffect(() => { const key = (event) => { if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); setSearchOpen(true) } if (event.key === 'Escape') { setSearchOpen(false); setNotificationsOpen(false); setMobileOpen(false) } }; window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key) }, [])
  useEffect(() => { if (searchOpen) setTimeout(() => searchRef.current?.focus(), 0) }, [searchOpen])
  const navigate = (id) => { onNavigate(id); setMobileOpen(false); setSearchOpen(false); setQuery('') }
  const results = navGroups.flatMap((group) => group.items).filter((item) => item.label.toLowerCase().includes(query.toLowerCase()))

  return <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
    <aside className={`app-sidebar ${mobileOpen ? 'is-open' : ''}`} aria-label="Primary navigation">
      <div className="sidebar-brand"><button className="brand-mark" onClick={() => navigate('dashboard')} aria-label="Go to Research"><Zap size={18} /></button><div className="brand-name"><strong>InsightForge</strong><span>Research OS</span></div><button className="icon-button sidebar-toggle" onClick={() => setCollapsed(!collapsed)} aria-label="Toggle sidebar">{collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}</button></div>
      <button className="new-research-button" onClick={onNewResearch}><Plus size={17} /><span>New research</span><kbd>N</kbd></button>
      <nav className="sidebar-nav">{navGroups.map((group) => <div className="nav-group" key={group.label}><p className="nav-group-label">{group.label}</p>{group.items.map(({ id, label, icon: Icon }) => <button key={id} onClick={() => navigate(id)} className={`nav-item ${activeTab === id ? 'is-active' : ''}`} aria-current={activeTab === id ? 'page' : undefined}><Icon size={17} /><span>{label}</span>{id === 'reviews' && <b className="nav-count">3</b>}</button>)}</div>)}</nav>
      <div className="sidebar-footer"><button className="nav-item" onClick={() => setSearchOpen(true)}><Search size={17} /><span>Search</span><kbd>⌘ K</kbd></button><button className="nav-item"><CircleHelp size={17} /><span>Help & support</span></button><div className="workspace-card"><div className="workspace-avatar">AC</div><div><strong>Acme Research</strong><span>Enterprise plan</span></div><ChevronDown size={15} /></div></div>
    </aside>
    {mobileOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
    <section className="app-main"><header className="topbar"><div className="topbar-left"><button className="icon-button mobile-menu" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={20} /></button><div className="breadcrumbs"><span>Acme Research</span><ChevronDown size={13} /><i>/</i><strong>{title}</strong></div></div><div className="topbar-actions"><button className="global-search" onClick={() => setSearchOpen(true)}><Search size={17} /><span>Search workspace</span><kbd>⌘ K</kbd></button><div className={`workflow-indicator ${workflowActive ? 'is-running' : ''}`}><span /><em>{workflowActive ? 'Research running' : 'All systems operational'}</em></div><button className="icon-button" onClick={toggleTheme} aria-label="Toggle color theme">{theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}</button><div className="notification-wrap"><button className="icon-button has-notification" onClick={() => setNotificationsOpen(!notificationsOpen)} aria-label="Notifications"><Bell size={18} /></button>{notificationsOpen && <div className="notification-panel"><div><strong>Notifications</strong><button onClick={() => setNotificationsOpen(false)}><X size={15} /></button></div><p><b>Research workspace ready</b><span>Your agent system is online and ready to run.</span></p><p><b>Export center synced</b><span>Generated files are available in Exports.</span></p></div>}</div><button className="profile-button"><span>PD</span><ChevronDown size={14} /></button></div></header><main className="page-content"><div className="page-heading"><div><p className="eyebrow">Workspace / {title}</p><h1>{title}</h1><p>{description}</p></div>{activeTab === 'dashboard' && <button className="primary-button" onClick={onNewResearch}><Plus size={16} /> New research</button>}</div>{children}</main></section>
    {searchOpen && <div className="command-overlay" role="dialog" aria-modal="true" aria-label="Search workspace"><button className="command-backdrop" onClick={() => setSearchOpen(false)} aria-label="Close search" /><div className="command-dialog"><div className="command-input"><Search size={18} /><input ref={searchRef} value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search pages and actions…" /><kbd>ESC</kbd></div><p>Navigation</p>{results.map(({ id, label, icon: Icon }) => <button key={id} onClick={() => navigate(id)}><Icon size={17} />{label}<span>Open</span></button>)}{!results.length && <div className="command-empty">No matching workspace pages.</div>}<footer><span><Command size={13} /> K to open search</span><span>↑ ↓ to navigate</span></footer></div></div>}
    <div className="theme-preference" aria-label="Theme preference"><button className={preference === 'light' ? 'selected' : ''} onClick={() => setPreference('light')} aria-label="Use light theme"><Sun size={14} /></button><button className={preference === 'system' ? 'selected' : ''} onClick={() => setPreference('system')} aria-label="Use system theme"><Settings size={14} /></button><button className={preference === 'dark' ? 'selected' : ''} onClick={() => setPreference('dark')} aria-label="Use dark theme"><Moon size={14} /></button></div>
  </div>
}
