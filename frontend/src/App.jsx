import React, { useState } from 'react'
import { launchResearch } from './services/api'
import { useLocalStorage } from './hooks/useLocalStorage'
import Dashboard from './components/Dashboard'

export default function App() {
  const [topic, setTopic] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [report, setReport] = useState(null) // Keep for backward compatibility or direct final report rendering

  // Manage workflow history
  const [history, setHistory] = useLocalStorage('workflow_history', [])
  const [currentWorkflowId, setCurrentWorkflowId] = useState(null)

  // ── Main research handler ─────────────────────────────────────────────────
  const handleResearch = async (submittedTopic) => {
    const trimmed = (submittedTopic || topic).trim()
    if (!trimmed) return

    setLoading(true)
    setError(null)
    setReport(null)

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
        setError(err.response.data?.detail || `Server error ${err.response.status}`)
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
    setReport(null)
    setError(null)
    setTopic('')
  }

  // ── Handle selecting past workflow ────────────────────────────────────────
  const handleSelectWorkflow = (id) => {
    setCurrentWorkflowId(id)
    setReport(null) // We can rely on dashboard fetching the summary instead
    setTopic('')
  }

  return (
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
  )
}
