import { useState } from 'react'
import { launchResearch } from './services/api'
import { useLocalStorage } from './hooks/useLocalStorage'
import Dashboard from './components/Dashboard'
import DocumentManagement from './components/DocumentManagement'
import ReviewQueue from './components/ReviewQueue'
import Analytics from './components/Analytics'
import Templates from './components/Templates'
import Scheduler from './components/Scheduler'
import ExportDashboard from './components/ExportDashboard'
import AppShell from './components/AppShell'
import { ThemeProvider } from './components/ThemeProvider'

export default function App() {
  const [topic, setTopic] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Manage workflow history
  const [history, setHistory] = useLocalStorage('workflow_history', [])
  const [currentWorkflowId, setCurrentWorkflowId] = useState(null)

  // ── Main research handler ─────────────────────────────────────────────────
  const handleResearch = async (submittedTopic) => {
    const trimmed = (submittedTopic || topic).trim()
    if (!trimmed) return

    setLoading(true)
    setError(null)

    try {
      // Launch research. Backend returns ResearchResponse
      const res = await launchResearch(trimmed)
      
      const newWf = {
        id: res.workflow_id,
        topic: trimmed,
        status: res.workflow_status,
        timestamp: Date.now()
      }

      setHistory(prev => [newWf, ...prev])
      setCurrentWorkflowId(res.workflow_id)

    } catch (err) {
      if (err.code === 'ECONNABORTED' || err.code === 'ERR_NETWORK') {
        setError(
          'Cannot connect to the backend. Make sure the FastAPI server is running.'
        )
      } else if (err.response) {
        const detail = err.response.data?.detail
        if (Array.isArray(detail)) {
          setError(detail.map(d => d.msg).join(', '))
        } else {
          setError(detail || `Server error ${err.response.status}`)
        }
      } else {
        setError(err.message || 'An unexpected error occurred.')
      }
    } finally {
      setLoading(false)
    }
  }

  // ── Reset to initial state ────────────────────────────────────────────────
  const handleReset = () => {
    setCurrentWorkflowId(null)
    setError(null)
    setTopic('')
  }

  // ── Handle selecting past workflow ────────────────────────────────────────
  const handleSelectWorkflow = (id) => {
    setCurrentWorkflowId(id)
    setTopic('')
  }

  const [activeTab, setActiveTab] = useState('dashboard')

  return (
    <ThemeProvider>
      <AppShell
        activeTab={activeTab}
        onNavigate={setActiveTab}
        onNewResearch={() => { handleReset(); setActiveTab('dashboard') }}
        workflowActive={loading || Boolean(currentWorkflowId)}
      >
        {activeTab === 'dashboard' && (
          <Dashboard
            topic={topic}
            setTopic={setTopic}
            loading={loading}
            error={error}
            onResearch={handleResearch}
            onReset={handleReset}
            
            history={history}
            currentWorkflowId={currentWorkflowId}
            onSelectWorkflow={handleSelectWorkflow}
          />
        )}
        
        {activeTab === 'reviews' && (
          <ReviewQueue />
        )}

        {activeTab === 'documents' && (
          <DocumentManagement />
        )}

        {activeTab === 'analytics' && (
          <Analytics />
        )}

        {activeTab === 'templates' && (
          <Templates />
        )}

        {activeTab === 'scheduler' && (
          <Scheduler />
        )}

        {activeTab === 'export' && (
          <ExportDashboard />
        )}
      </AppShell>
    </ThemeProvider>
  )
}
