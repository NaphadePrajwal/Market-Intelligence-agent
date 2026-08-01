import React from 'react'
import { Circle, CheckCircle2, Clock, XCircle, AlertCircle } from 'lucide-react'

export default function WorkflowTimeline({ tasks, onSelectTask, selectedTaskId }) {
  if (!tasks || tasks.length === 0) return null

  // Helper to determine status style
  const getStatusConfig = (status) => {
    switch (status) {
      case 'COMPLETED':
        return { icon: CheckCircle2, color: 'text-emerald-400', border: 'border-emerald-500/20', bg: 'bg-emerald-500/5' }
      case 'RUNNING':
        return { icon: Clock, color: 'text-amber-400', border: 'border-amber-500/30', bg: 'bg-amber-500/10 shadow-glow-sm animate-pulse-slow' }
      case 'FAILED':
        return { icon: XCircle, color: 'text-red-400', border: 'border-red-500/30', bg: 'bg-red-500/10' }
      case 'PLANNED':
      case 'PENDING':
      default:
        return { icon: Circle, color: 'text-slate-500', border: 'border-white/5', bg: 'bg-transparent' }
    }
  }

  return (
    <div className="glass-panel p-5 rounded-2xl w-full flex-1">
      <h3 className="font-display font-semibold text-white mb-6 flex items-center gap-2">
        <AlertCircle size={16} className="text-violet-400" />
        Execution Timeline
      </h3>

      <div className="relative pl-3 space-y-4 before:absolute before:inset-y-2 before:left-[19px] before:w-[2px] before:bg-white/5">
        {tasks.map((task) => {
          const conf = getStatusConfig(task.status)
          const Icon = conf.icon
          const isActive = selectedTaskId === task.id

          return (
            <div 
              key={task.id} 
              onClick={() => onSelectTask(task.id)}
              className={`relative pl-8 p-3 rounded-xl cursor-pointer transition-all border
                ${conf.bg} ${conf.border} 
                ${isActive ? 'ring-1 ring-violet-500/50 bg-violet-500/5' : 'hover:bg-white/[0.02]'}
              `}
            >
              {/* Timeline dot */}
              <div className={`absolute left-0 top-1/2 -translate-y-1/2 -ml-[11px] w-5 h-5 rounded-full bg-surface border-4 border-surface flex items-center justify-center z-10`}>
                <div className={`w-2 h-2 rounded-full ${conf.color.replace('text-', 'bg-')}`} />
              </div>

              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <Icon size={14} className={conf.color} />
                    <span className={`text-xs font-bold uppercase tracking-wider ${conf.color}`}>
                      {task.status}
                    </span>
                  </div>
                  <h4 className="text-sm font-medium text-white">{task.title}</h4>
                </div>
                
                {task.execution_metadata?.actual_duration_s > 0 && (
                  <span className="text-xs font-mono text-muted2 shrink-0">
                    {task.execution_metadata.actual_duration_s.toFixed(1)}s
                  </span>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
