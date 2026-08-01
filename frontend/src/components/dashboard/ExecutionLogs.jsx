import React, { useEffect, useRef } from 'react'
import { Terminal } from 'lucide-react'

export default function ExecutionLogs({ logs }) {
  const scrollRef = useRef(null)

  useEffect(() => {
    // Auto-scroll to bottom on new logs
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [logs])

  if (!logs || !logs.execution_logs) return null

  const logLines = logs.execution_logs

  return (
    <div className="glass-panel rounded-2xl w-full flex-1 flex flex-col overflow-hidden min-h-[300px]">
      <div className="px-5 py-3 border-b border-white/10 flex items-center gap-2 bg-white/[0.02]">
        <Terminal size={16} className="text-slate-400" />
        <h3 className="font-display font-semibold text-sm text-white">Live Execution Logs</h3>
      </div>
      
      <div 
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-4 bg-[#0A0A0A]/50 font-mono text-xs leading-relaxed custom-scrollbar"
      >
        {logLines.length === 0 ? (
          <span className="text-muted">Waiting for logs...</span>
        ) : (
          logLines.map((line, i) => {
            // Simple parsing to highlight timestamps and keywords
            // E.g. [2026-07-31T15:22:10] START planner_task
            const match = line.match(/^(\[[^\]]+\])\s+(.*)$/)
            if (match) {
              const [, timestamp, rest] = match
              const isError = rest.includes('FAIL') || rest.includes('error') || rest.includes('Exception')
              const isComplete = rest.includes('COMPLETE')
              const isStart = rest.includes('START')

              return (
                <div key={i} className="mb-1 break-words">
                  <span className="text-slate-500 mr-2">{timestamp}</span>
                  <span className={`
                    ${isError ? 'text-red-400' 
                    : isComplete ? 'text-emerald-400' 
                    : isStart ? 'text-cyan-400' 
                    : 'text-slate-300'}
                  `}>
                    {rest}
                  </span>
                </div>
              )
            }
            return <div key={i} className="mb-1 break-words text-slate-300">{line}</div>
          })
        )}
      </div>
    </div>
  )
}
