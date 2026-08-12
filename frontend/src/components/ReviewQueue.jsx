import React, { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { CheckCircle, XCircle, RefreshCw, AlertTriangle, Info, Clock, Activity, Target, PieChart, Timer } from 'lucide-react'
import { fetchPendingReviews, fetchReviewDetails, performReviewAction, fetchReviewStats } from '../services/api'

export default function ReviewQueue() {
  const [pendingReviews, setPendingReviews] = useState([])
  const [stats, setStats] = useState(null)
  const [selectedWorkflowId, setSelectedWorkflowId] = useState(null)
  const [details, setDetails] = useState(null)
  const [loading, setLoading] = useState(false)
  const [comment, setComment] = useState('')

  const fetchPending = async () => {
    try {
      setLoading(true)
      const res = await fetchPendingReviews()
      setPendingReviews(res.pending_reviews)
      const s = await fetchReviewStats()
      setStats(s)
    } catch (err) {
      console.error("Failed to fetch pending reviews", err)
    } finally {
      setLoading(false)
    }
  }

  const fetchDetails = async (workflowId) => {
    try {
      setLoading(true)
      const data = await fetchReviewDetails(workflowId)
      setDetails(data)
      setSelectedWorkflowId(workflowId)
    } catch (err) {
      console.error("Failed to fetch review details", err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchPending()
  }, [])

  const handleAction = async (action) => {
    if (!selectedWorkflowId) return
    try {
      setLoading(true)
      await performReviewAction(selectedWorkflowId, action, "Admin", comment)
      setComment('')
      setSelectedWorkflowId(null)
      setDetails(null)
      fetchPending()
    } catch (err) {
      console.error(`Failed to ${action} workflow`, err)
    } finally {
      setLoading(false)
    }
  }

  if (selectedWorkflowId && details) {
    return (
      <div className="flex-1 overflow-y-auto p-6 md:p-10 text-white">
        <button onClick={() => setSelectedWorkflowId(null)} className="mb-6 text-indigo-400 hover:text-indigo-300 flex items-center gap-2">
          &larr; Back to Queue
        </button>
        
        <div className="max-w-4xl mx-auto space-y-8">
          <div className="flex justify-between items-start">
            <div>
              <h1 className="text-3xl font-bold font-display">{details.topic}</h1>
              <div className="flex items-center gap-3 mt-2 text-sm text-muted">
                <span>Workflow ID: {details.workflow_id}</span>
                <span className="px-2 py-0.5 rounded-full bg-yellow-500/20 text-yellow-300 font-medium">Pending Review</span>
              </div>
            </div>
          </div>

          {/* Metrics */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className={`p-4 rounded-xl border ${details.verification_score < 90 ? 'bg-red-500/10 border-red-500/30' : 'bg-card border-white/5'}`}>
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><CheckCircle className="w-4 h-4" /> Verification Score</div>
              <div className={`text-2xl font-bold ${details.verification_score < 90 ? 'text-red-400' : 'text-white'}`}>{details.verification_score}/100</div>
            </div>
            <div className={`p-4 rounded-xl border ${details.hallucination_count > 0 ? 'bg-orange-500/10 border-orange-500/30' : 'bg-card border-white/5'}`}>
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><AlertTriangle className="w-4 h-4" /> Hallucinations</div>
              <div className={`text-2xl font-bold ${details.hallucination_count > 0 ? 'text-orange-400' : 'text-white'}`}>{details.hallucination_count} detected</div>
            </div>
            <div className="p-4 rounded-xl bg-card border border-white/5">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><Info className="w-4 h-4" /> Verified Claims</div>
              <div className="text-2xl font-bold text-white">{details.verified_claims}</div>
            </div>
          </div>

          {/* Feedback */}
          {details.verification_feedback?.length > 0 && (
            <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-6">
              <h3 className="text-lg font-bold text-red-400 mb-3 flex items-center gap-2"><AlertTriangle className="w-5 h-5"/> Verification Issues</h3>
              <ul className="list-disc pl-5 space-y-2 text-sm text-red-200">
                {details.verification_feedback.map((f, i) => <li key={i}>{f}</li>)}
              </ul>
            </div>
          )}

          {/* Report Draft */}
          <div className="bg-card border border-white/10 rounded-xl p-6 md:p-10">
            <h2 className="text-xl font-bold mb-6">Report Draft</h2>
            <div className="prose prose-invert prose-indigo max-w-none">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{details.report_draft}</ReactMarkdown>
            </div>
          </div>

          {/* Action Panel */}
          <div className="bg-surface/50 border border-white/10 p-6 rounded-xl space-y-4">
            <h3 className="font-semibold text-lg">Review Decision</h3>
            <textarea
              className="w-full bg-black/30 border border-white/10 rounded-lg p-3 text-sm focus:ring-2 focus:ring-indigo-500 outline-none text-white resize-none"
              rows="3"
              placeholder="Add review comments or revision instructions..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
            <div className="flex gap-4 pt-2">
              <button onClick={() => handleAction('approve')} className="flex-1 bg-green-500/20 hover:bg-green-500/30 text-green-300 border border-green-500/30 py-2.5 rounded-lg font-medium transition flex items-center justify-center gap-2">
                <CheckCircle className="w-4 h-4"/> Approve
              </button>
              <button onClick={() => handleAction('request-revision')} className="flex-1 bg-orange-500/20 hover:bg-orange-500/30 text-orange-300 border border-orange-500/30 py-2.5 rounded-lg font-medium transition flex items-center justify-center gap-2">
                <RefreshCw className="w-4 h-4"/> Request Revision
              </button>
              <button onClick={() => handleAction('reject')} className="flex-1 bg-red-500/20 hover:bg-red-500/30 text-red-300 border border-red-500/30 py-2.5 rounded-lg font-medium transition flex items-center justify-center gap-2">
                <XCircle className="w-4 h-4"/> Reject
              </button>
            </div>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="flex-1 p-6 md:p-10 text-white overflow-y-auto">
      <div className="max-w-6xl mx-auto space-y-8">
        <header className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold font-display text-transparent bg-clip-text bg-gradient-to-r from-white to-white/70">
              Human Review Queue
            </h1>
            <p className="text-muted mt-2">Workflows waiting for manual inspection.</p>
          </div>
          <button onClick={fetchPending} className="p-2 hover:bg-white/10 rounded-full transition" title="Refresh">
            <RefreshCw className={`w-5 h-5 text-muted ${loading ? 'animate-spin' : ''}`} />
          </button>
        </header>

        {stats && (
          <div className="grid grid-cols-2 md:grid-cols-6 gap-4 mb-8">
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><Activity className="w-4 h-4" /> Pending Reviews</div>
              <div className="text-2xl font-bold">{stats.pending}</div>
            </div>
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><CheckCircle className="w-4 h-4 text-green-400" /> Approved Reports</div>
              <div className="text-2xl font-bold">{stats.approved}</div>
            </div>
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><XCircle className="w-4 h-4 text-red-400" /> Rejected Reports</div>
              <div className="text-2xl font-bold">{stats.rejected}</div>
            </div>
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><RefreshCw className="w-4 h-4 text-orange-400" /> Revision Requests</div>
              <div className="text-2xl font-bold">{stats.revisions}</div>
            </div>
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><PieChart className="w-4 h-4 text-indigo-400" /> Approval Rate</div>
              <div className="text-2xl font-bold">{stats.approval_rate}%</div>
            </div>
            <div className="bg-card border border-white/5 p-4 rounded-xl">
              <div className="text-sm text-muted mb-1 flex items-center gap-2"><Timer className="w-4 h-4 text-cyan-400" /> Avg Review Time</div>
              <div className="text-2xl font-bold">{stats.average_review_time_s}s</div>
            </div>
          </div>
        )}

        {pendingReviews.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-20 text-center border border-white/5 rounded-2xl bg-card">
            <CheckCircle className="w-12 h-12 text-green-400/50 mb-4" />
            <h3 className="text-xl font-bold mb-2">All clear!</h3>
            <p className="text-muted">There are no workflows awaiting approval.</p>
          </div>
        ) : (
          <div className="grid gap-4">
            {pendingReviews.map(review => (
              <div key={review.workflow_id} className="bg-card border border-white/5 p-6 rounded-xl hover:bg-white/[0.03] transition flex flex-col md:flex-row md:items-center justify-between gap-6">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-3 mb-2">
                    <span className="px-2.5 py-1 text-xs font-medium rounded-md bg-yellow-500/20 text-yellow-300 border border-yellow-500/20">Pending Review</span>
                    <span className="text-xs text-muted font-mono"><Clock className="inline w-3 h-3 mr-1"/> {new Date(review.created_at).toLocaleString()}</span>
                  </div>
                  <h3 className="text-lg font-bold truncate">{review.topic}</h3>
                  <div className="flex items-center gap-6 mt-3 text-sm text-muted">
                    <span className={`flex items-center gap-1.5 ${review.verification_score < 90 ? 'text-red-400' : ''}`}>
                      <CheckCircle className="w-4 h-4"/> Verification: {review.verification_score}/100
                    </span>
                    <span className={`flex items-center gap-1.5 ${review.hallucination_count > 0 ? 'text-orange-400' : ''}`}>
                      <AlertTriangle className="w-4 h-4"/> Hallucinations: {review.hallucination_count}
                    </span>
                  </div>
                </div>
                <div>
                  <button 
                    onClick={() => fetchDetails(review.workflow_id)}
                    className="w-full md:w-auto px-6 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg transition"
                  >
                    Review Report
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
