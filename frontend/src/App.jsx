import React, { useState } from 'react'
import axios from 'axios'
import Dashboard from './components/Dashboard'

/**
 * App.jsx — root application state and API orchestration.
 *
 * State:
 *   topic   — current input string
 *   report  — enriched response object { report, topic, generated_at, saved_path }
 *   loading — true while the agent crew is running
 *   error   — string message when the request fails
 *
 * API:
 *   POST http://localhost:8000/api/research  { topic }
 *   Proxied via Vite dev-server (vite.config.js) so no CORS issues in dev.
 */

export default function App() {
  const [topic,   setTopic]   = useState('')
  const [report,  setReport]  = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState(null)

  // ── Main research handler ─────────────────────────────────────────────────
  const handleResearch = async (submittedTopic) => {
    const trimmed = (submittedTopic || topic).trim()
    if (!trimmed) return

    setLoading(true)
    setReport(null)
    setError(null)

    try {
      const res = await axios.post(
        'http://localhost:8000/api/research',
        { topic: trimmed },
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 300_000, // 5 min — agent crew can take up to 3 min
        }
      )

      // Backend returns { report, topic, generated_at, saved_path }
      setReport(res.data)

    } catch (err) {
      if (axios.isCancel(err)) return

      if (err.code === 'ECONNABORTED' || err.code === 'ERR_NETWORK') {
        setError(
          'Cannot connect to the backend. ' +
          'Make sure the FastAPI server is running: ' +
          'cd backend && uvicorn app.main:app --reload --port 8000'
        )
      } else if (err.response) {
        // Server responded with a non-2xx status
        const detail = err.response.data?.detail || `Server error ${err.response.status}`
        setError(detail)
      } else {
        setError(err.message || 'An unexpected error occurred.')
      }
    } finally {
      setLoading(false)
    }
  }

  // ── Reset to initial state ────────────────────────────────────────────────
  const handleReset = () => {
    setReport(null)
    setError(null)
    setTopic('')
  }

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <Dashboard
      topic={topic}
      setTopic={setTopic}
      loading={loading}
      report={report}
      error={error}
      onResearch={handleResearch}
      onReset={handleReset}
    />
  )
}
