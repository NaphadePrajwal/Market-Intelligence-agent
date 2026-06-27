import React, { useState, useEffect } from 'react'
import { Search, Globe, FileText, PenLine, CheckCircle, Loader2 } from 'lucide-react'

const STEPS = [
  { icon: Loader2,    label: 'Initialising Research Crew',          detail: 'Spinning up Lead Researcher + Executive Writer agents…' },
  { icon: Search,     label: 'Searching the Web',                   detail: 'Lead Researcher querying DuckDuckGo for relevant sources…' },
  { icon: Globe,      label: 'Scraping & Analysing Sources',        detail: 'Reading and extracting intelligence from top web pages…' },
  { icon: PenLine,    label: 'Drafting Executive Report',           detail: 'Executive Writer structuring findings into 7-section report…' },
  { icon: FileText,   label: 'Compiling & Saving Report',           detail: 'Formatting markdown and persisting report to disk…' },
  { icon: CheckCircle,label: 'Finalising',                          detail: 'Almost there — just a moment more…' },
]

const STEP_DURATION_MS = 18000   // ~18 s per step (steps 0-4), total ~90 s

export default function LoadingIndicator({ topic }) {
  const [currentStep, setCurrentStep] = useState(0)

  useEffect(() => {
    if (currentStep >= STEPS.length - 1) return
    const timer = setTimeout(() => setCurrentStep((s) => s + 1), STEP_DURATION_MS)
    return () => clearTimeout(timer)
  }, [currentStep])

  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] animate-fade-in">

      {/* ── Orbital spinner ── */}
      <div className="relative w-24 h-24 mb-8">
        {/* Centre core */}
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="w-10 h-10 rounded-full bg-brand/20 border border-brand/40 flex items-center justify-center animate-pulse-glow">
            <div className="w-4 h-4 rounded-full bg-brand" />
          </div>
        </div>
        {/* Outer orbit ring */}
        <div className="absolute inset-0 rounded-full border border-brand/20" />
        {/* Orbiting dot 1 */}
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="orbit-dot w-3 h-3 rounded-full bg-brand shadow-lg shadow-brand/50" />
        </div>
        {/* Orbiting dot 2 */}
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="orbit-dot-reverse w-2 h-2 rounded-full bg-purple-400 shadow-md shadow-purple-400/50" />
        </div>
        {/* Inner ring */}
        <div className="absolute inset-4 rounded-full border border-brand/10 animate-spin-slow" style={{ borderTopColor: 'rgba(99,102,241,0.5)' }} />
      </div>

      {/* ── Topic banner ── */}
      <div className="mb-8 text-center">
        <p className="text-muted text-sm uppercase tracking-widest mb-2">Researching</p>
        <h2 className="text-2xl font-bold text-white max-w-xl px-4 leading-snug">"{topic}"</h2>
      </div>

      {/* ── Step list ── */}
      <div className="glass-card rounded-2xl p-6 w-full max-w-lg space-y-4">
        {STEPS.map((step, idx) => {
          const Icon = step.icon
          const isDone    = idx < currentStep
          const isActive  = idx === currentStep
          const isPending = idx > currentStep

          return (
            <div
              key={idx}
              className={`flex items-start gap-4 transition-all duration-500 ${
                isPending ? 'opacity-30' : 'opacity-100'
              } ${isActive ? 'step-enter' : ''}`}
            >
              {/* Icon */}
              <div className={`mt-0.5 w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
                isDone   ? 'bg-emerald-500/20 text-emerald-400' :
                isActive ? 'bg-brand/20 text-brand-light' :
                           'bg-slate-700/50 text-slate-500'
              }`}>
                <Icon size={14} className={isActive ? 'animate-spin' : ''} />
              </div>

              {/* Text */}
              <div className="flex-1 min-w-0">
                <p className={`text-sm font-semibold leading-tight ${
                  isDone   ? 'text-emerald-400' :
                  isActive ? 'text-white' :
                             'text-slate-500'
                }`}>
                  {isDone ? '✓ ' : ''}{step.label}
                </p>
                {isActive && (
                  <p className="text-xs text-muted mt-0.5 step-enter">{step.detail}</p>
                )}
              </div>

              {/* Active pulse bar */}
              {isActive && (
                <div className="shrink-0 mt-2">
                  <div className="flex gap-1">
                    {[0,1,2].map((i) => (
                      <div
                        key={i}
                        className="w-1 h-4 rounded-full bg-brand animate-pulse"
                        style={{ animationDelay: `${i * 0.2}s` }}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>

      <p className="mt-6 text-xs text-muted text-center max-w-sm">
        The agent crew is browsing the web and writing your report.
        This typically takes <span className="text-slate-400 font-medium">60–180 seconds</span>.
      </p>
    </div>
  )
}
