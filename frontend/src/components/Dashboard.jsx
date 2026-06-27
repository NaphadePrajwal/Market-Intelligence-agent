import React from 'react'
import { Search, Zap, BarChart2, Globe, Cpu, AlertCircle } from 'lucide-react'
import LoadingIndicator from './LoadingIndicator'
import ReportDisplay    from './ReportDisplay'

const EXAMPLE_TOPICS = [
  'EV Battery Market 2025',
  'Generative AI in Healthcare',
  'Quantum Computing Industry Outlook',
  'Global Semiconductor Supply Chain',
  'Sustainable Aviation Fuel Market',
  'Decentralized Finance (DeFi) Trends',
]

const FEATURE_PILLS = [
  { icon: Globe,    label: 'Live Web Research' },
  { icon: Cpu,      label: 'AI Agent Crew' },
  { icon: BarChart2,label: 'Executive Reports' },
]

export default function Dashboard({
  topic, setTopic, loading, report, error, onResearch, onReset,
}) {
  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      onResearch()
    }
  }

  const showInput  = !loading && !report
  const showLoading = loading
  const showReport  = !loading && report

  return (
    <div className="min-h-screen bg-surface flex flex-col">

      {/* ── Background decoration ── */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-[-20%] left-[-10%] w-[600px] h-[600px] rounded-full bg-brand/5 blur-3xl" />
        <div className="absolute bottom-[-10%] right-[-5%] w-[500px] h-[500px] rounded-full bg-purple-600/5 blur-3xl" />
        <div className="absolute top-[40%] left-[50%] w-[300px] h-[300px] rounded-full bg-cyan-500/3 blur-3xl" />
      </div>

      {/* ── Header ── */}
      <header className="relative z-10 border-b border-border/50 bg-card/40 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-brand flex items-center justify-center shadow-lg shadow-brand/30">
              <Zap size={18} className="text-white" />
            </div>
            <div>
              <h1 className="text-base font-bold text-white leading-tight">Market Intelligence Agent</h1>
              <p className="text-xs text-muted">Autonomous AI Research Platform</p>
            </div>
          </div>

          {/* Status badge */}
          <div className="flex items-center gap-2">
            {showLoading ? (
              <span className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-amber-400 text-xs font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                Agents Working
              </span>
            ) : showReport ? (
              <span className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                Report Ready
              </span>
            ) : (
              <span className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-brand/10 border border-brand/30 text-brand-light text-xs font-medium">
                <span className="w-1.5 h-1.5 rounded-full bg-brand animate-pulse" />
                Ready
              </span>
            )}
          </div>
        </div>
      </header>

      {/* ── Main content ── */}
      <main className="relative z-10 flex-1 max-w-6xl mx-auto w-full px-6 py-10">

        {/* ── Hero ── */}
        {showInput && (
          <div className="text-center mb-10 animate-fade-in">
            <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-brand/10 border border-brand/20 text-brand-light text-sm font-medium mb-6">
              <Zap size={14} />
              Powered by LangChain + Groq Llama 3 70B
            </div>
            <h2 className="text-4xl sm:text-5xl font-extrabold text-white mb-4 leading-tight">
              Research Any Market
              <span className="block gradient-text mt-1">In Minutes, Not Days</span>
            </h2>
            <p className="text-muted text-lg max-w-2xl mx-auto mb-8">
              Deploy an autonomous AI agent crew to search the web, synthesise intelligence,
              and generate a publication-ready executive report — on any topic you choose.
            </p>

            {/* Feature pills */}
            <div className="flex flex-wrap items-center justify-center gap-3 mb-10">
              {FEATURE_PILLS.map(({ icon: Icon, label }) => (
                <div key={label} className="flex items-center gap-2 px-4 py-2 rounded-full glass-card text-sm text-slate-300">
                  <Icon size={14} className="text-brand-light" />
                  {label}
                </div>
              ))}
            </div>

            {/* ── Input card ── */}
            <div className="max-w-2xl mx-auto">
              <div className="gradient-border mb-4">
                <textarea
                  id="research-topic-input"
                  className="w-full bg-transparent text-white placeholder-muted text-base p-4 rounded-xl resize-none outline-none leading-relaxed"
                  rows={3}
                  placeholder="Enter any market, industry trend, or research topic…&#10;e.g. 'Global EV Battery Market 2025 competitive landscape'"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  onKeyDown={handleKeyDown}
                  maxLength={500}
                />
              </div>

              <div className="flex items-center justify-between mb-6">
                <span className="text-xs text-muted">Ctrl+Enter to submit</span>
                <span className="text-xs text-muted">{topic.length}/500</span>
              </div>

              <button
                id="launch-research-btn"
                onClick={() => onResearch()}
                disabled={!topic.trim()}
                className="btn-primary w-full py-4 px-6 rounded-xl bg-brand hover:bg-brand-dark disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold text-base flex items-center justify-center gap-3 shadow-xl shadow-brand/20 transition-all duration-300"
              >
                <Search size={18} />
                Launch Research Crew
              </button>

              {/* Error */}
              {error && (
                <div className="mt-4 flex items-start gap-3 p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm animate-fade-in">
                  <AlertCircle size={16} className="mt-0.5 shrink-0" />
                  <p>{error}</p>
                </div>
              )}
            </div>

            {/* ── Example chips ── */}
            <div className="mt-8 max-w-2xl mx-auto">
              <p className="text-xs text-muted uppercase tracking-widest mb-3">Quick examples</p>
              <div className="flex flex-wrap gap-2 justify-center">
                {EXAMPLE_TOPICS.map((ex) => (
                  <button
                    key={ex}
                    id={`example-${ex.replace(/\s+/g, '-').toLowerCase()}`}
                    onClick={() => { setTopic(ex); onResearch(ex) }}
                    className="px-3 py-1.5 rounded-full glass-card text-xs text-slate-300 hover:text-white hover:border-brand/50 transition-all duration-200 border border-transparent"
                  >
                    {ex}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* ── Loading ── */}
        {showLoading && <LoadingIndicator topic={topic} />}

        {/* ── Report ── */}
        {showReport && (
          <ReportDisplay
            report={report}
            onReset={onReset}
          />
        )}
      </main>

      {/* ── Footer ── */}
      <footer className="relative z-10 border-t border-border/30 py-4 text-center text-xs text-muted">
        Market Intelligence Agent · LangChain + Groq Llama 3 · Reports saved to disk
      </footer>
    </div>
  )
}
