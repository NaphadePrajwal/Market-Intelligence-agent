import { useState, useEffect } from 'react'
import {
  fetchWorkflowSummary,
  fetchWorkflowTasks,
  fetchWorkflowLogs,
  fetchWorkflowMetrics
} from '../services/api'

/**
 * Custom hook to poll and manage real-time workflow state.
 */
export function useWorkflow(workflowId) {
  const [summary, setSummary] = useState(null)
  const [tasks, setTasks] = useState(null)
  const [logs, setLogs] = useState(null)
  const [metrics, setMetrics] = useState(null)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!workflowId) {
      setSummary(null)
      setTasks(null)
      setLogs(null)
      setMetrics(null)
      setError(null)
      return
    }

    let isMounted = true
    let interval = null
    setIsLoading(true)
    setError(null)

    const TERMINAL_STATES = new Set(['completed', 'failed', 'waiting_approval'])

    const pollData = async () => {
      try {
        const [sumRes, tskRes, logRes, metRes] = await Promise.allSettled([
          fetchWorkflowSummary(workflowId),
          fetchWorkflowTasks(workflowId),
          fetchWorkflowLogs(workflowId),
          fetchWorkflowMetrics(workflowId)
        ])

        if (!isMounted) return

        if (sumRes.status === 'fulfilled') {
          setSummary(sumRes.value)
          // Stop polling once the workflow has reached a terminal state
          if (TERMINAL_STATES.has(sumRes.value?.workflow_status)) {
            clearInterval(interval)
          }
        }
        if (tskRes.status === 'fulfilled') setTasks(tskRes.value)
        if (logRes.status === 'fulfilled') setLogs(logRes.value)
        if (metRes.status === 'fulfilled') setMetrics(metRes.value)

        // If the summary call itself failed, treat it as an error
        if (sumRes.status === 'rejected') {
          setError(sumRes.reason?.response?.data?.detail || sumRes.reason?.message || 'Failed to fetch workflow summary')
        } else {
          setError(null)
        }
      } catch (err) {
        if (isMounted) setError(err.message)
      } finally {
        if (isMounted) setIsLoading(false)
      }
    }

    // Initial fetch
    pollData()

    // Poll every 2 seconds until terminal state
    interval = setInterval(pollData, 2000)

    return () => {
      isMounted = false
      clearInterval(interval)
    }
  }, [workflowId])

  // Stop polling if the workflow is completed or failed
  // We'll leave it polling for now as React handles updates gracefully,
  // or we can add a check inside `pollData`.

  return {
    summary,
    tasks,
    logs,
    metrics,
    isLoading,
    error
  }
}
