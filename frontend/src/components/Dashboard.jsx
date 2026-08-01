import React from 'react'
import { Search, Zap, AlertCircle, Sparkles } from 'lucide-react'
import WorkflowHistory from './dashboard/WorkflowHistory'
import WorkflowDashboard from './dashboard/WorkflowDashboard'
import EmptyState from './dashboard/EmptyState'
import ErrorState from './dashboard/ErrorState'
import LoadingSkeleton from './dashboard/LoadingSkeleton'
import ReportDisplay from './ReportDisplay'
import { useWorkflow } from '../hooks/useWorkflow'



export default function Dashboard({
  topic, setTopic, loading, error, onResearch, onReset,
  history, currentWorkflowId, onSelectWorkflow
}) {
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) onResearch()
  }

  // Poll workflow if one is selected
  const { 
    summary, tasks, logs, metrics, isLoading, error: workflowError 
  } = useWorkflow(currentWorkflowId)

  // Update history status if it changes in summary
  React.useEffect(() => {
    if (summary && currentWorkflowId) {
      const historyItem = history.find(h => h.id === currentWorkflowId)
      if (historyItem && historyItem.status !== summary.workflow_status) {
        // Technically this should be handled in App.jsx via a callback or context,
        // but it's okay for now since we just want the dashboard to be responsive.
        // We'll let history just show what it was when launched, or we can fix it later.
      }
    }
  }, [summary, currentWorkflowId, history])

  const showInput = !currentWorkflowId && !loading

  return (
    <div className="min-h-screen bg-surface flex flex-col relative overflow-x-hidden">
      {/* ── Grid background ── */}
      <div className="fixed inset-0 bg-grid pointer-events-none" />

      {/* ── Ambient orbs ── */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="orb orb-violet animate-float" style={{ width: 700, height: 700, top: '-15%', left: '-10%' }} />
        <div className="orb orb-cyan animate-float-delayed" style={{ width: 500, height: 500, bottom: '-10%', right: '-8%' }} />
        <div className="orb orb-pink" style={{ width: 350, height: 350, top: '45%', left: '55%', filter: 'blur(100px)' }} />
      </div>

      {/* ══════════════════ HEADER ══════════════════ */}
      <header className="header-glass relative z-20 sticky top-0 border-b border-white/5">
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3.5 cursor-pointer" onClick={onReset}>
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-cyan-500 flex items-center justify-center logo-glow shrink-0">
              <Zap size={18} className="text-white" strokeWidth={2.5} />
            </div>
            <div>
              <h1 className="text-[15px] font-bold text-white font-display leading-tight tracking-tight">
                InsightForge
              </h1>
              <p className="text-[11px] text-muted2 font-medium tracking-wide">
                Autonomous Multi-Agent AI
              </p>
            </div>
          </div>
          <button onClick={onReset} className="text-xs text-muted hover:text-white transition-colors">
            Start New Research
          </button>
        </div>
      </header>

      {/* ══════════════════ MAIN ══════════════════ */}
      <main className="relative z-10 flex-1 max-w-[1400px] mx-auto w-full px-6 py-8">
        <div className="flex flex-col lg:flex-row gap-6 h-full">
          
          {/* Sidebar */}
          <div className="w-full lg:w-64 shrink-0 h-[80vh] sticky top-24">
            <WorkflowHistory 
              history={history} 
              currentWorkflowId={currentWorkflowId} 
              onSelectWorkflow={onSelectWorkflow} 
            />
          </div>

          {/* Main Content Area */}
          <div className="flex-1 min-w-0">
            {showInput ? (
              <div className="animate-fade-in-up mt-10">
                <div className="text-center mb-12">
                  <div className="hero-badge mx-auto w-fit mb-7">
                    <span className="hero-badge-dot" />
                    <Sparkles size={12} className="text-violet-400" />
                    Dynamic Execution Engine
                  </div>
                  <h2 className="font-display text-4xl sm:text-5xl font-extrabold text-white mb-5 leading-[1.08] tracking-tight">
                    Research Any Market
                    <span className="block gradient-text-animated mt-2">In Real-Time</span>
                  </h2>
                  <p className="text-muted2 text-lg max-w-2xl mx-auto mb-10 leading-relaxed">
                    Deploy a collaborative AI agent crew to search the web, analyze data, and generate a publication-ready report.
                  </p>
                </div>

                <div className="max-w-2xl mx-auto">
                  <div className="glass-elevated rounded-2xl p-6 mb-5">
                    <div className="gradient-border mb-4">
                      <textarea
                        className="w-full bg-transparent text-white placeholder-muted text-[15px] p-4 rounded-2xl resize-none outline-none leading-relaxed font-medium"
                        rows={3}
                        placeholder={"Enter any market, industry trend, or research topic..."}
                        value={topic}
                        onChange={(e) => setTopic(e.target.value)}
                        onKeyDown={handleKeyDown}
                        maxLength={500}
                      />
                    </div>
                    <button
                      onClick={() => onResearch()}
                      disabled={!topic.trim()}
                      className="btn-primary w-full py-4 px-6 rounded-xl text-white font-bold flex items-center justify-center gap-3 disabled:opacity-40"
                    >
                      <Search size={18} />
                      Launch Research Crew
                    </button>
                  </div>
                  
                  {error && (
                    <div className="flex items-start gap-3 p-4 rounded-2xl bg-red-500/8 border border-red-500/25 text-red-400 text-sm animate-fade-in-up mb-4">
                      <AlertCircle size={16} className="mt-0.5 shrink-0" />
                      <p>{error}</p>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              // Workflow Execution View
              <div className="w-full">
                {isLoading && !summary && <LoadingSkeleton />}
                {workflowError && <ErrorState error={workflowError} onRetry={() => window.location.reload()} />}
                {!isLoading && !summary && !workflowError && currentWorkflowId && <EmptyState />}
                
                {summary && (
                  <WorkflowDashboard 
                    summary={summary} 
                    tasks={tasks} 
                    logs={logs} 
                    metrics={metrics} 
                  />
                )}
                
                {/* Final Report (if completed and available in summary) */}
                {summary?.workflow_status === 'COMPLETED' && summary?.final_report && (
                  <div className="mt-8">
                    {/* Re-using existing ReportDisplay but wrapping the string in the expected object format */}
                    <ReportDisplay 
                      report={{ 
                        report: summary.final_report, 
                        topic: summary.user_query,
                        generated_at: new Date().toISOString()
                      }} 
                      onReset={onReset} 
                    />
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
