import React from 'react'

export default function ProgressBar({ completedTasks, totalTasks }) {
  const pct = totalTasks > 0 ? Math.round((completedTasks / totalTasks) * 100) : 0

  return (
    <div className="w-full">
      <div className="flex justify-between items-center mb-2">
        <span className="text-sm font-medium text-muted2">Progress</span>
        <span className="text-sm font-bold text-violet-400">{pct}%</span>
      </div>
      <div className="h-2 rounded-full bg-white/5 overflow-hidden">
        <div
          className="h-full rounded-full bg-gradient-to-r from-violet-600 to-cyan-500 relative overflow-hidden transition-all duration-1000 ease-out"
          style={{ width: `${Math.max(pct, 2)}%` }} // Minimum 2% width so it's visible early
        >
          <div className="progress-shimmer absolute inset-0" />
        </div>
      </div>
    </div>
  )
}
