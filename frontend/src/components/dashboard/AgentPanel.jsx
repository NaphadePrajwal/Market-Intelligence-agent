import React from 'react'
import { Bot, Search, BarChart2, PenTool, CheckSquare } from 'lucide-react'

export default function AgentPanel({ metrics, tasks }) {
  if (!metrics || !metrics.tasks_by_agent) return null

  // Map agent names to specific icons and colors
  const AGENT_CONFIG = {
    research: { icon: Search, label: 'Research Agent', color: 'text-cyan-400', bg: 'bg-cyan-500/10' },
    analysis: { icon: BarChart2, label: 'Analysis Agent', color: 'text-blue-400', bg: 'bg-blue-500/10' },
    writer: { icon: PenTool, label: 'Writer Agent', color: 'text-violet-400', bg: 'bg-violet-500/10' },
    editor: { icon: CheckSquare, label: 'Editor Agent', color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
    planner: { icon: Bot, label: 'Planner Agent', color: 'text-fuchsia-400', bg: 'bg-fuchsia-500/10' },
  }

  // Display all known agents + any unexpected ones dynamically
  const agents = Object.entries(metrics.tasks_by_agent).map(([key, data]) => {
    const config = AGENT_CONFIG[key] || { icon: Bot, label: key, color: 'text-slate-400', bg: 'bg-white/5' }
    
    // Find the current/last task for this agent
    const agentTasks = tasks.filter(t => t.agent === key)
    const currentTask = agentTasks.find(t => t.status === 'RUNNING') || agentTasks.at(-1)

    return {
      id: key,
      ...config,
      ...data,
      currentTaskTitle: currentTask?.title || 'Idle',
    }
  })

  // We want to skip planner in this panel if it's already shown in PlannerCard
  const filteredAgents = agents.filter(a => a.id !== 'planner')

  return (
    <div className="glass-panel p-5 rounded-2xl w-full">
      <h3 className="font-display font-semibold text-white mb-5 flex items-center gap-2">
        <Bot size={16} className="text-cyan-400" />
        Agent Activity Panel
      </h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {filteredAgents.map(agent => (
          <div key={agent.id} className="bg-white/[0.03] border border-white/5 p-4 rounded-xl flex items-start gap-4">
            <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${agent.bg}`}>
              <agent.icon size={20} className={agent.color} />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between mb-1">
                <h4 className="text-sm font-semibold text-white">{agent.label}</h4>
                <span className={`text-[10px] uppercase font-bold px-1.5 py-0.5 rounded
                  ${agent.status === 'RUNNING' ? 'bg-amber-500/20 text-amber-400 animate-pulse'
                  : agent.status === 'COMPLETED' ? 'bg-emerald-500/20 text-emerald-400'
                  : agent.status === 'FAILED' ? 'bg-red-500/20 text-red-400'
                  : 'bg-white/10 text-slate-400'}`}>
                  {agent.status}
                </span>
              </div>
              <p className="text-xs text-slate-300 truncate mb-3" title={agent.currentTaskTitle}>
                {agent.currentTaskTitle}
              </p>
              
              <div className="flex items-center gap-4 text-xs font-mono text-muted">
                <span>{agent.duration_s > 0 ? `${agent.duration_s.toFixed(1)}s` : '-'}</span>
                <span>{agent.tokens > 0 ? `${agent.tokens.toLocaleString()} tkns` : '-'}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
