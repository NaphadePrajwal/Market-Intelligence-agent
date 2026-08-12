import { AlertCircle, ArrowUpRight, FileText, History, Search, Sparkles, WandSparkles } from 'lucide-react'
import WorkflowHistory from './dashboard/WorkflowHistory'
import WorkflowDashboard from './dashboard/WorkflowDashboard'
import EmptyState from './dashboard/EmptyState'
import ErrorState from './dashboard/ErrorState'
import LoadingSkeleton from './dashboard/LoadingSkeleton'
import ReportDisplay from './ReportDisplay'
import { useWorkflow } from '../hooks/useWorkflow'

const suggestions = ['India EV charging infrastructure', 'AI adoption in retail banking', 'Global semiconductor supply outlook']

export default function Dashboard({ topic, setTopic, loading, error, onResearch, onReset, history, currentWorkflowId, onSelectWorkflow }) {
  const { summary, tasks, logs, metrics, isLoading, error: workflowError } = useWorkflow(currentWorkflowId)
  const showInput = !currentWorkflowId && !loading
  const handleKeyDown = (event) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) onResearch() }

  return <div className="research-page">
    {showInput ? <div className="research-landing">
      <section className="research-composer-card">
        <div className="composer-intro"><span className="section-icon"><WandSparkles size={18} /></span><div><p className="eyebrow">Autonomous research</p><h2>What would you like to understand?</h2><p>Frame a question, and InsightForge will plan, investigate, validate, and format the answer.</p></div></div>
        <div className="research-input-wrap">
          <textarea value={topic} onChange={(event) => setTopic(event.target.value)} onKeyDown={handleKeyDown} maxLength={500} rows={4} placeholder="Explore a market, industry trend, competitor, or investment thesis…" aria-label="Research topic" />
          <div className="composer-footer"><span>Use <kbd>Ctrl</kbd> <kbd>Enter</kbd> to run</span><span>{topic.length}/500</span><button onClick={() => onResearch()} disabled={!topic.trim()} className="primary-button"><Sparkles size={16} /> Launch research <ArrowUpRight size={15} /></button></div>
        </div>
        {error && <div className="inline-error"><AlertCircle size={17} /><span>{error}</span></div>}
        <div className="suggestion-row"><span>Try an example</span>{suggestions.map((value) => <button key={value} onClick={() => setTopic(value)}>{value}</button>)}</div>
      </section>
      <section className="research-support-grid">
        <div className="capability-card"><div className="capability-icon"><Search size={18} /></div><div><strong>Evidence-first research</strong><p>Parallel agents find and cross-check relevant sources.</p></div></div>
        <div className="capability-card"><div className="capability-icon"><FileText size={18} /></div><div><strong>Decision-ready reports</strong><p>Get structured outputs with sources and verification signals.</p></div></div>
        <div className="capability-card"><div className="capability-icon"><History size={18} /></div><div><strong>Persistent workflow history</strong><p>Return to past runs whenever you need context.</p></div></div>
      </section>
    </div> : <div className="workflow-layout">
      <aside className="workflow-history-panel"><WorkflowHistory history={history} currentWorkflowId={currentWorkflowId} onSelectWorkflow={onSelectWorkflow} /></aside>
      <section className="workflow-content">
        <div className="workflow-context"><button onClick={onReset}>New research</button><span>Current workflow</span><strong>{summary?.user_query || history.find((item) => item.id === currentWorkflowId)?.topic || 'Preparing research…'}</strong></div>
        {isLoading && !summary && <LoadingSkeleton />}
        {workflowError && <ErrorState error={workflowError} onRetry={() => window.location.reload()} />}
        {!isLoading && !summary && !workflowError && currentWorkflowId && <EmptyState />}
        {summary && <WorkflowDashboard summary={summary} tasks={tasks} logs={logs} metrics={metrics} />}
        {summary?.workflow_status === 'completed' && summary?.final_report && <div className="report-section"><ReportDisplay report={{ report: summary.final_report, topic: summary.user_query, generated_at: new Date().toISOString(), workflow_id: summary.workflow_id }} onReset={onReset} /></div>}
      </section>
    </div>}
  </div>
}
