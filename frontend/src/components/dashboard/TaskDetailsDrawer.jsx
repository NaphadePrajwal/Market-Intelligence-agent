import React from 'react'
import { X, Box, Tag, Key, Code } from 'lucide-react'

export default function TaskDetailsDrawer({ taskId, tasks, onClose }) {
  if (!taskId) return null

  const task = tasks.find(t => t.id === taskId)
  if (!task) return null

  const {
    title, description, agent, status, priority, depends_on,
    execution_metadata, metadata, error_info, logs
  } = task

  return (
    <>
      {/* Backdrop */}
      <div 
        className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40 transition-opacity"
        onClick={onClose}
      />
      
      {/* Drawer */}
      <div className="fixed inset-y-0 right-0 w-full max-w-md bg-surface border-l border-white/10 z-50 shadow-2xl flex flex-col transform transition-transform duration-300 ease-in-out translate-x-0">
        
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-white/10">
          <h3 className="text-lg font-display font-semibold text-white truncate pr-4">
            {title}
          </h3>
          <button 
            onClick={onClose}
            className="p-2 hover:bg-white/10 rounded-full transition-colors text-slate-400 hover:text-white"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5 custom-scrollbar space-y-6">
          
          {/* Status & Agent */}
          <div className="flex items-center gap-3">
            <span className={`text-xs uppercase font-bold px-2 py-1 rounded
              ${status === 'RUNNING' ? 'bg-amber-500/20 text-amber-400 animate-pulse'
              : status === 'COMPLETED' ? 'bg-emerald-500/20 text-emerald-400'
              : status === 'FAILED' ? 'bg-red-500/20 text-red-400'
              : 'bg-white/10 text-slate-400'}`}>
              {status}
            </span>
            <span className="text-sm font-medium text-slate-300 flex items-center gap-1.5">
              <Box size={14} className="text-violet-400" />
              Agent: {agent}
            </span>
          </div>

          <div>
            <p className="text-sm text-slate-300 leading-relaxed">
              {description}
            </p>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="glass-panel p-3 rounded-xl">
              <span className="text-[10px] uppercase font-bold text-muted2 tracking-wider">Duration</span>
              <p className="text-sm font-medium text-white mt-1">
                {execution_metadata.actual_duration_s ? `${execution_metadata.actual_duration_s.toFixed(1)}s` : '-'}
              </p>
            </div>
            <div className="glass-panel p-3 rounded-xl">
              <span className="text-[10px] uppercase font-bold text-muted2 tracking-wider">Tokens</span>
              <p className="text-sm font-medium text-white mt-1">
                {execution_metadata.actual_token_usage?.toLocaleString() || '-'}
              </p>
            </div>
          </div>

          {error_info && (
            <div className="bg-red-500/10 border border-red-500/20 p-4 rounded-xl text-red-300 text-sm">
              <p className="font-bold mb-1">Error:</p>
              <p className="break-words font-mono text-xs">{error_info}</p>
            </div>
          )}

          {metadata?.required_tools && metadata.required_tools.length > 0 && (
            <div>
              <h4 className="text-xs uppercase font-bold text-muted2 mb-2 flex items-center gap-1.5">
                <Code size={14} /> Tools Used
              </h4>
              <div className="flex flex-wrap gap-2">
                {metadata.required_tools.map(tool => (
                  <span key={tool} className="text-xs bg-white/5 border border-white/10 px-2 py-1 rounded-md text-slate-300">
                    {tool}
                  </span>
                ))}
              </div>
            </div>
          )}

          {depends_on && depends_on.length > 0 && (
            <div>
              <h4 className="text-xs uppercase font-bold text-muted2 mb-2 flex items-center gap-1.5">
                <Key size={14} /> Dependencies
              </h4>
              <div className="flex flex-col gap-1.5">
                {depends_on.map(dep => {
                  const depTask = tasks.find(t => t.id === dep)
                  return (
                    <div key={dep} className="text-xs bg-white/5 border border-white/10 px-3 py-2 rounded-lg text-slate-300 truncate">
                      {depTask ? depTask.title : dep}
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {logs && logs.length > 0 && (
            <div>
              <h4 className="text-xs uppercase font-bold text-muted2 mb-2 flex items-center gap-1.5">
                <Tag size={14} /> Task Logs
              </h4>
              <div className="bg-[#0A0A0A]/50 p-3 rounded-xl font-mono text-[10px] text-slate-400 space-y-1.5 max-h-48 overflow-y-auto custom-scrollbar">
                {logs.map((l, i) => (
                  <div key={i} className="break-words">
                    <span className="text-slate-500 mr-2">{l.timestamp.split('T')[1]?.split('.')[0]}</span>
                    <span className={l.level === 'error' ? 'text-red-400' : l.level === 'warning' ? 'text-amber-400' : 'text-slate-300'}>
                      {l.message}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </>
  )
}
