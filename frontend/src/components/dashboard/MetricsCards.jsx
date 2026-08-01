import React from 'react'
import { Clock, CheckCircle2, XCircle, LayoutGrid, Layers, Timer } from 'lucide-react'

export default function MetricsCards({ metrics }) {
  const formatTime = (s) => (s > 0 ? `${s.toFixed(1)}s` : '0s')
  
  const cards = [
    { 
      label: 'Execution Time', 
      value: formatTime(metrics.execution_time_s), 
      icon: Clock,
      color: 'text-violet-400',
      bg: 'bg-violet-500/10'
    },
    { 
      label: 'Total Tasks', 
      value: metrics.task_count, 
      icon: LayoutGrid,
      color: 'text-blue-400',
      bg: 'bg-blue-500/10'
    },
    { 
      label: 'Completed', 
      value: metrics.completed_tasks, 
      icon: CheckCircle2,
      color: 'text-emerald-400',
      bg: 'bg-emerald-500/10'
    },
    { 
      label: 'Failed', 
      value: metrics.failed_tasks, 
      icon: XCircle,
      color: 'text-red-400',
      bg: 'bg-red-500/10'
    },
    { 
      label: 'Parallelizable', 
      value: metrics.parallelizable_task_count, 
      icon: Layers,
      color: 'text-cyan-400',
      bg: 'bg-cyan-500/10'
    },
    { 
      label: 'Total Tokens', 
      value: metrics.token_usage?.toLocaleString() || '0', 
      icon: Timer, // Not ideal icon, but visually okay
      color: 'text-amber-400',
      bg: 'bg-amber-500/10'
    },
  ]

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
      {cards.map((card, i) => (
        <div key={i} className="glass-panel p-4 rounded-xl flex flex-col">
          <div className="flex items-center gap-3 mb-2">
            <div className={`p-2 rounded-lg ${card.bg}`}>
              <card.icon size={16} className={card.color} />
            </div>
            <span className="text-xs font-medium text-muted2">{card.label}</span>
          </div>
          <span className="text-xl font-display font-bold text-white mt-auto">
            {card.value}
          </span>
        </div>
      ))}
    </div>
  )
}
