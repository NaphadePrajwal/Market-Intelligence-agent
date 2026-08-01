import React from 'react'
import ProgressBar from './ProgressBar'
import { Clock, Key } from 'lucide-react'

export default function WorkflowHeader({ summary }) {
  if (!summary) return null

  const isWorking = summary.workflow_status === 'EXECUTING' || summary.workflow_status === 'CREATED'
  const isDone = summary.workflow_status === 'COMPLETED'
  const isFailed = summary.workflow_status === 'FAILED'

  const formatElapsed = (s) => {
    if (s == null) return '0s'
    const m = Math.floor(s / 60)
    const sec = Math.floor(s % 60)
    return m > 0 ? `${m}m ${sec}s` : `${sec}s`
  }

  return (
    <div className="glass-elevated rounded-2xl p-6 w-full mb-6 relative overflow-hidden group">
      <div className="absolute inset-0 bg-gradient-to-br from-violet-500/5 to-transparent pointer-events-none" />
      
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-6 relative z-10">
        <div className="flex-1">
          <div className="flex items-center gap-3 mb-2">
            <h2 className="text-xl font-display font-bold text-white leading-tight">
              {summary.user_query}
            </h2>
            
            {isWorking && (
              <span className="status-badge status-working text-xs px-2.5 py-1">
                <span className="status-dot bg-amber-400 status-dot-pulse" />
                Working
              </span>
            )}
            {isDone && (
              <span className="status-badge status-done text-xs px-2.5 py-1">
                <span className="status-dot bg-emerald-400" />
                Completed
              </span>
            )}
            {isFailed && (
              <span className="status-badge bg-red-500/10 text-red-400 border border-red-500/20 text-xs px-2.5 py-1">
                <span className="status-dot bg-red-400" />
                Failed
              </span>
            )}
          </div>
          
          <div className="flex items-center gap-4 text-xs font-mono text-muted">
            <span className="flex items-center gap-1.5 bg-white/5 px-2 py-1 rounded-md">
              <Key size={12} className="text-violet-400" />
              {summary.workflow_id}
            </span>
            <span className="flex items-center gap-1.5 bg-white/5 px-2 py-1 rounded-md">
              <Clock size={12} className="text-cyan-400" />
              {formatElapsed(summary.total_duration_s)}
            </span>
          </div>
        </div>

        <div className="w-full md:w-64 shrink-0">
          <ProgressBar 
            completedTasks={summary.completed} 
            totalTasks={summary.total_tasks || 5} // Fallback to 5 for initial loading 
          />
        </div>
      </div>
    </div>
  )
}
