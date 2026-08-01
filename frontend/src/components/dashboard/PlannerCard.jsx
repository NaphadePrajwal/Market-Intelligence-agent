import React from 'react'
import { BrainCircuit, CheckCircle2 } from 'lucide-react'

export default function PlannerCard({ summary, metrics, tasks }) {
  // If tasks are available, we can count dependencies or find parallel tasks
  // For now, rely heavily on metrics.

  const planTime = metrics?.planning_time_s || 0
  const model = metrics?.model_used || summary?.metadata?.model || 'unknown'
  const isPlanned = planTime > 0 || (tasks?.tasks?.length > 0)

  return (
    <div className="glass-panel p-5 rounded-2xl w-full">
      <div className="flex items-center justify-between mb-4 pb-4 border-b border-white/5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-violet-500/10 flex items-center justify-center">
            <BrainCircuit size={20} className="text-violet-400" />
          </div>
          <div>
            <h3 className="font-display font-semibold text-white">Dynamic Planner</h3>
            <p className="text-xs text-muted">Agentic Architecture Generation</p>
          </div>
        </div>
        {isPlanned ? (
          <span className="status-badge status-done text-xs px-2.5 py-1">
            <CheckCircle2 size={12} className="mr-1 inline-block text-emerald-400" />
            Planned
          </span>
        ) : (
          <span className="status-badge status-working text-xs px-2.5 py-1">
            Planning...
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-[11px] text-muted uppercase font-semibold tracking-wider mb-1">Planning Duration</p>
          <p className="text-sm font-medium text-white">{planTime > 0 ? `${planTime.toFixed(1)}s` : '-'}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted uppercase font-semibold tracking-wider mb-1">Model Used</p>
          <p className="text-sm font-medium text-white truncate" title={model}>{model}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted uppercase font-semibold tracking-wider mb-1">Tasks Generated</p>
          <p className="text-sm font-medium text-white">{metrics?.task_count || '-'}</p>
        </div>
        <div>
          <p className="text-[11px] text-muted uppercase font-semibold tracking-wider mb-1">Parallel Paths</p>
          <p className="text-sm font-medium text-white">{metrics?.parallelizable_task_count || '0'}</p>
        </div>
      </div>
    </div>
  )
}
