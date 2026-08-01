import React from 'react'
import { History, ChevronRight } from 'lucide-react'

export default function WorkflowHistory({ history, currentWorkflowId, onSelectWorkflow }) {
  
  if (!history || history.length === 0) {
    return (
      <div className="glass-panel p-5 rounded-2xl h-full flex flex-col items-center justify-center text-center">
        <History size={24} className="text-muted2 mb-3" />
        <p className="text-sm font-medium text-muted">No history yet.</p>
        <p className="text-xs text-muted2 mt-1">Submit a topic to begin.</p>
      </div>
    )
  }

  return (
    <div className="glass-panel rounded-2xl h-full flex flex-col overflow-hidden">
      <div className="px-5 py-4 border-b border-white/10 flex items-center gap-2 bg-white/[0.02]">
        <History size={16} className="text-violet-400" />
        <h3 className="font-display font-semibold text-sm text-white">Workflow History</h3>
      </div>
      
      <div className="flex-1 overflow-y-auto p-2 space-y-1 custom-scrollbar">
        {history.map((wf) => {
          const isActive = wf.id === currentWorkflowId
          return (
            <button
              key={wf.id}
              onClick={() => onSelectWorkflow(wf.id)}
              className={`w-full text-left p-3 rounded-xl transition-all flex items-center justify-between group
                ${isActive 
                  ? 'bg-violet-500/15 border border-violet-500/25 shadow-glow-sm' 
                  : 'hover:bg-white/5 border border-transparent'
                }`}
            >
              <div className="min-w-0 pr-3">
                <p className={`text-sm font-medium truncate mb-1 ${isActive ? 'text-white' : 'text-slate-300'}`}>
                  {wf.topic}
                </p>
                <div className="flex items-center gap-2 text-xs">
                  <span className={`px-1.5 py-0.5 rounded text-[10px] uppercase font-bold
                    ${wf.status === 'COMPLETED' ? 'bg-emerald-500/20 text-emerald-400' 
                    : wf.status === 'FAILED' ? 'bg-red-500/20 text-red-400'
                    : 'bg-amber-500/20 text-amber-400'}`}>
                    {wf.status}
                  </span>
                  <span className="text-muted2 font-mono truncate">{wf.id.split('-')[0]}...</span>
                </div>
              </div>
              <ChevronRight size={14} className={`shrink-0 transition-transform ${isActive ? 'text-violet-400 translate-x-0.5' : 'text-slate-600 group-hover:text-slate-400'}`} />
            </button>
          )
        })}
      </div>
    </div>
  )
}
