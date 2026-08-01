import React from 'react'
import { Activity } from 'lucide-react'

export default function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[50vh] text-center animate-fade-in-up">
      <div className="w-16 h-16 rounded-full bg-white/5 flex items-center justify-center mb-6">
        <Activity size={32} className="text-muted2" />
      </div>
      <h3 className="text-2xl font-display font-bold text-white mb-3">No Active Workflow</h3>
      <p className="text-muted text-lg max-w-md">
        Select a previous workflow from the history sidebar, or start a new research task to view real-time agent execution.
      </p>
    </div>
  )
}
