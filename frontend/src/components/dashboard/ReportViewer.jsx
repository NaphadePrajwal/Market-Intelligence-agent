import React, { useEffect, useState } from 'react'
import axios from 'axios'
import ReportDisplay from '../ReportDisplay'
import LoadingSkeleton from './LoadingSkeleton'

const API_BASE_URL = 'http://localhost:8002/api'

/**
 * Fetches the workflow summary (which includes final_report) and renders
 * the completed report through the existing ReportDisplay component.
 */
export default function ReportViewer({ workflowId }) {
  const [reportData, setReportData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!workflowId) return

    let isMounted = true
    setLoading(true)

    axios.get(`${API_BASE_URL}/workflow/${workflowId}`)
      .then(res => {
        if (!isMounted) return
        const summary = res.data
        if (summary?.final_report) {
          setReportData({
            report: summary.final_report,
            topic: summary.user_query || 'Research Report',
            generated_at: summary.completed_at || new Date().toISOString(),
          })
        } else {
          setError('Report content not available. The workflow may still be processing.')
        }
      })
      .catch(err => {
        if (isMounted) {
          setError(err.response?.data?.detail || err.message || 'Failed to load report.')
        }
      })
      .finally(() => {
        if (isMounted) setLoading(false)
      })

    return () => { isMounted = false }
  }, [workflowId])

  if (loading) return <LoadingSkeleton />

  if (error) {
    return (
      <div className="glass-panel rounded-2xl p-6 text-center text-red-400 text-sm">
        {error}
      </div>
    )
  }

  if (!reportData) return null

  return (
    <div className="mt-2 animate-fade-in-up">
      <ReportDisplay report={reportData} onReset={() => window.location.reload()} />
    </div>
  )
}
