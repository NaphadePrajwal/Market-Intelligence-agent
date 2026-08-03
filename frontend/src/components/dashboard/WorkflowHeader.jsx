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
            {summary.quality_status && (
              <span className={`flex items-center gap-1.5 px-2 py-1 rounded-md ${summary.quality_status.includes('PASS') ? 'bg-emerald-500/10 text-emerald-400' : summary.quality_status === 'REWRITE' ? 'bg-amber-500/10 text-amber-400' : 'bg-white/5 text-gray-400'}`}>
                Quality: {summary.quality_status}
              </span>
            )}
            {summary.verification_status && (
              <span className={`flex items-center gap-1.5 px-2 py-1 rounded-md ${summary.verification_status.includes('PASS') ? 'bg-emerald-500/10 text-emerald-400' : summary.verification_status === 'REWRITE' ? 'bg-amber-500/10 text-amber-400' : 'bg-white/5 text-gray-400'}`}>
                Fact Check: {summary.verification_status}
              </span>
            )}
            {summary.hallucination_count > 0 && (
              <span className="flex items-center gap-1.5 bg-red-500/10 px-2 py-1 rounded-md text-red-400">
                Hallucinations: {summary.hallucination_count}
              </span>
            )}
            {summary.memory_count > 0 && (
              <span className="flex items-center gap-1.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 px-2 py-1 rounded-md">
                Memory: Loaded ({summary.memory_count})
              </span>
            )}
            {summary.retrieval_metadata && summary.retrieval_metadata.length > 0 && (
              <span className="flex items-center gap-1.5 bg-purple-500/10 text-purple-400 border border-purple-500/20 px-2 py-1 rounded-md">
                Docs: Injected
              </span>
            )}
            {summary.llm_routing_metadata && summary.llm_routing_metadata.length > 0 && (
              <span className="flex items-center gap-1.5 bg-pink-500/10 text-pink-400 border border-pink-500/20 px-2 py-1 rounded-md" title={summary.llm_routing_metadata.map(m => `${m.agent}: ${m.provider}`).join(', ')}>
                Router: {summary.llm_routing_metadata[0].provider}
              </span>
            )}
            {summary.memory_storage_status === 'SAVED' && (
              <span className="flex items-center gap-1.5 bg-indigo-500/10 text-indigo-400 px-2 py-1 rounded-md">
                Memory: Archived
              </span>
            )}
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
