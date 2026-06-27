import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import {
  Copy, Download, RotateCcw, CheckCheck, FileText,
  Clock, HardDrive, Zap,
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

export default function ReportDisplay({ report, onReset }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(report.report)
      setCopied(true)
      setTimeout(() => setCopied(false), 2500)
    } catch {
      // fallback
      const ta = document.createElement('textarea')
      ta.value = report.report
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
      setCopied(true)
      setTimeout(() => setCopied(false), 2500)
    }
  }

  const handleDownload = () => {
    const slug = report.topic.toLowerCase().replace(/\s+/g, '_').slice(0, 40)
    const filename = `market_report_${slug}.md`
    const blob = new Blob([report.report], { type: 'text/markdown;charset=utf-8' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href     = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  }

  const wordCount = report.report.trim().split(/\s+/).length

  return (
    <div className="report-reveal max-w-4xl mx-auto">

      {/* ── Meta bar ── */}
      <div className="glass-card rounded-2xl p-4 mb-4 flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2 text-xs text-muted">
          <FileText size={13} className="text-brand-light" />
          <span className="text-slate-300 font-medium truncate max-w-[300px]">{report.topic}</span>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted">
          <Clock size={13} />
          {formatDate(report.generated_at)}
        </div>
        <div className="flex items-center gap-2 text-xs text-muted">
          <Zap size={13} />
          ~{wordCount.toLocaleString()} words
        </div>
        {report.saved_path && (
          <div className="flex items-center gap-2 text-xs text-muted" title={report.saved_path}>
            <HardDrive size={13} className="text-emerald-400" />
            <span className="text-emerald-400/80">Saved: {formatPath(report.saved_path)}</span>
          </div>
        )}

        {/* Action buttons */}
        <div className="ml-auto flex items-center gap-2">
          <button
            id="copy-report-btn"
            onClick={handleCopy}
            title="Copy report to clipboard"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-card text-xs text-slate-300 hover:text-white hover:border-brand/40 transition-all duration-200 border border-transparent"
          >
            {copied
              ? <><CheckCheck size={13} className="text-emerald-400" /> Copied!</>
              : <><Copy size={13} /> Copy</>
            }
          </button>
          <button
            id="download-report-btn"
            onClick={handleDownload}
            title="Download as markdown file"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg glass-card text-xs text-slate-300 hover:text-white hover:border-brand/40 transition-all duration-200 border border-transparent"
          >
            <Download size={13} />
            Download .md
          </button>
          <button
            id="new-research-btn"
            onClick={onReset}
            title="Start a new research topic"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-brand/10 border border-brand/30 text-brand-light hover:bg-brand/20 text-xs font-medium transition-all duration-200"
          >
            <RotateCcw size={13} />
            New Research
          </button>
        </div>
      </div>

      {/* ── Report card ── */}
      <div className="glass-card rounded-2xl p-8 report-prose">
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            // Override anchor to open in new tab
            a: ({ node, ...props }) => (
              <a {...props} target="_blank" rel="noopener noreferrer" />
            ),
            // Style tables
            table: ({ node, ...props }) => (
              <div className="overflow-x-auto my-4">
                <table {...props} />
              </div>
            ),
          }}
        >
          {report.report}
        </ReactMarkdown>
      </div>

      {/* ── Bottom actions ── */}
      <div className="mt-6 flex flex-col sm:flex-row gap-3 justify-center">
        <button
          onClick={handleDownload}
          className="btn-primary flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-brand text-white font-semibold text-sm shadow-lg shadow-brand/20 transition-all duration-300"
        >
          <Download size={16} />
          Download Full Report
        </button>
        <button
          onClick={onReset}
          className="flex items-center justify-center gap-2 px-6 py-3 rounded-xl glass-card text-slate-300 hover:text-white font-semibold text-sm transition-all duration-200 border border-transparent hover:border-brand/30"
        >
          <RotateCcw size={16} />
          Research Another Topic
        </button>
      </div>
    </div>
  )
}
