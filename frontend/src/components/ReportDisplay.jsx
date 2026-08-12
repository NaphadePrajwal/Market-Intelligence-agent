import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Copy, Download, RotateCcw, CheckCheck, FileText,
  Clock, Zap, HardDrive, ChevronUp,
} from 'lucide-react'

function formatDate(iso) {
  try {
    return new Date(iso).toLocaleString('en-GB', {
      dateStyle: 'medium', timeStyle: 'short',
    })
  } catch { return iso }
}

function formatPath(path) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  return '…/' + parts.slice(-2).join('/')
}

import ExportDialog from './ExportDialog'

export default function ReportDisplay({ report, onReset }) {
  const [copied,   setCopied]   = useState(false)
  const [showTop,  setShowTop]  = useState(false)
  const [showExport, setShowExport] = useState(false)

  // Show scroll-to-top button after scrolling down
  React.useEffect(() => {
    const handler = () => setShowTop(window.scrollY > 400)
    window.addEventListener('scroll', handler)
    return () => window.removeEventListener('scroll', handler)
  }, [])

  const scrollToTop = () => window.scrollTo({ top: 0, behavior: 'smooth' })

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(report.report)
    } catch {
      const ta = document.createElement('textarea')
      ta.value = report.report
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
    }
    setCopied(true)
    setTimeout(() => setCopied(false), 2500)
  }

  const handleDownload = () => {
    const slug     = report.topic.toLowerCase().replace(/\s+/g, '_').slice(0, 40)
    const filename = `market_report_${slug}.md`
    const blob     = new Blob([report.report], { type: 'text/markdown;charset=utf-8' })
    const url      = URL.createObjectURL(blob)
    const a        = document.createElement('a')
    a.href = url; a.download = filename; a.click()
    URL.revokeObjectURL(url)
  }

  const wordCount = report.report.trim().split(/\s+/).length
  const readTime  = Math.ceil(wordCount / 200)

  return (
    <div className="report-reveal max-w-4xl mx-auto">

      {/* ══ Meta / action bar ══ */}
      <div className="glass-elevated rounded-2xl p-4 mb-5">
        {/* Top row — topic + meta chips */}
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <div className="flex items-center gap-2 min-w-0">
            <div className="w-7 h-7 rounded-lg bg-violet-500/15 border border-violet-500/25
                            flex items-center justify-center shrink-0">
              <FileText size={13} className="text-violet-400" />
            </div>
            <span className="text-white font-semibold text-[14px] truncate max-w-[360px]">
              {report.topic}
            </span>
          </div>

          <div className="flex flex-wrap gap-2 ml-auto">
            {/* Meta chips */}
            {[
              { icon: Clock,     val: formatDate(report.generated_at) },
              { icon: Zap,       val: `~${wordCount.toLocaleString()} words` },
              { icon: Zap,       val: `~${readTime} min read`,         cls: 'hidden sm:flex' },
              ...(report.saved_path ? [{
                icon: HardDrive,
                val: `Saved: ${formatPath(report.saved_path)}`,
                cls: 'text-emerald-400 border-emerald-500/20 bg-emerald-500/8',
                title: report.saved_path,
              }] : []),
            ].map(({ icon: Icon, val, cls = '', title }, i) => (
              <span key={i} title={title}
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg
                            text-[11px] font-medium bg-white/4 border border-white/8
                            text-muted2 ${cls}`}>
                <Icon size={11} />
                {val}
              </span>
            ))}
          </div>
        </div>

        <div className="divider my-3" />

        {/* Action buttons */}
        <div className="flex flex-wrap gap-2">
          <button
            id="copy-report-btn"
            onClick={handleCopy}
            className={`btn-ghost flex items-center gap-2 px-4 py-2 rounded-xl text-[13px] font-semibold
                        ${copied ? 'text-emerald-400 border-emerald-500/30 bg-emerald-500/8' : ''}`}
          >
            {copied
              ? <><CheckCheck size={14} /> Copied!</>
              : <><Copy size={14} /> Copy Report</>}
          </button>

          <button
            id="download-report-btn"
            onClick={handleDownload}
            className="btn-ghost flex items-center gap-2 px-4 py-2 rounded-xl text-[13px] font-semibold"
          >
            <Download size={14} /> Download .md
          </button>
          
          <button
            onClick={() => setShowExport(true)}
            className="btn-ghost flex items-center gap-2 px-4 py-2 rounded-xl text-[13px] font-semibold"
          >
            <FileText size={14} /> Export Report
          </button>

          <button
            id="new-research-btn"
            onClick={onReset}
            className="btn-secondary flex items-center gap-2 px-4 py-2 rounded-xl text-[13px] font-semibold ml-auto"
          >
            <RotateCcw size={14} /> New Research
          </button>
        </div>
      </div>

      {/* ══ Report content ══ */}
      <div className="glass-elevated rounded-2xl px-8 py-10 report-prose">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            a: ({ node, ...props }) => (
              <a {...props} target="_blank" rel="noopener noreferrer" />
            ),
            table: ({ node, ...props }) => (
              <div className="overflow-x-auto my-5">
                <table {...props} />
              </div>
            ),
          }}
        >
          {report.report}
        </ReactMarkdown>
      </div>

      {/* ══ Bottom CTA ══ */}
      <div className="mt-8 flex flex-col sm:flex-row gap-3 justify-center">
        <button
          onClick={handleDownload}
          className="btn-primary flex items-center justify-center gap-2.5
                     px-8 py-3.5 rounded-xl text-white font-bold text-[14px]"
        >
          <Download size={16} strokeWidth={2.5} />
          Download Full Report
        </button>
        <button
          onClick={onReset}
          className="btn-ghost flex items-center justify-center gap-2.5
                     px-8 py-3.5 rounded-xl font-bold text-[14px]"
        >
          <RotateCcw size={16} />
          Research Another Topic
        </button>
      </div>

      {/* ══ Scroll-to-top ══ */}
      {showTop && (
        <button
          onClick={scrollToTop}
          className="fixed bottom-8 right-8 z-50 w-11 h-11 rounded-full
                     bg-violet-600 hover:bg-violet-500 text-white
                     flex items-center justify-center shadow-brand
                     transition-all duration-200 hover:scale-110 animate-fade-in"
        >
          <ChevronUp size={18} strokeWidth={2.5} />
        </button>
      )}
      
      {showExport && (
        <ExportDialog workflowId={report.workflow_id} onClose={() => setShowExport(false)} />
      )}
    </div>
  )
}
