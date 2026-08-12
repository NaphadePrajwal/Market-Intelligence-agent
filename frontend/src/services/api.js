import axios from 'axios'

const API_BASE_URL = 'http://localhost:8002/api'

/**
 * Launch a new research workflow.
 * @param {string} topic 
 */
export const launchResearch = async (topic) => {
  const res = await axios.post(`${API_BASE_URL}/research`, { topic }, {
    headers: { 'Content-Type': 'application/json' },
    // Long timeout for the initial request (although it should return immediately if async,
    // we keep it high since currently it's synchronous)
    timeout: 300_000, 
  })
  return res.data
}

/**
 * Fetch high-level summary of a workflow.
 */
export const fetchWorkflowSummary = async (workflowId) => {
  const res = await axios.get(`${API_BASE_URL}/workflow/${workflowId}`)
  return res.data
}

/**
 * Fetch detailed tasks of a workflow.
 */
export const fetchWorkflowTasks = async (workflowId) => {
  const res = await axios.get(`${API_BASE_URL}/workflow/${workflowId}/tasks`)
  return res.data
}

/**
 * Fetch logs of a workflow.
 */
export const fetchWorkflowLogs = async (workflowId) => {
  const res = await axios.get(`${API_BASE_URL}/workflow/${workflowId}/logs`)
  return res.data
}

/**
 * Fetch execution metrics of a workflow.
 */
export const fetchWorkflowMetrics = async (workflowId) => {
  const res = await axios.get(`${API_BASE_URL}/workflow/${workflowId}/metrics`)
  return res.data
}

/**
 * Fetch pending reviews.
 */
export const fetchPendingReviews = async () => {
  const res = await axios.get(`${API_BASE_URL}/reviews/pending`)
  return res.data
}

/**
 * Fetch stats for HITL dashboard.
 */
export const fetchReviewStats = async () => {
  const res = await axios.get(`${API_BASE_URL}/reviews/stats`)
  return res.data
}

/**
 * Fetch review details.
 */
export const fetchReviewDetails = async (workflowId) => {
  const res = await axios.get(`${API_BASE_URL}/reviews/${workflowId}`)
  return res.data
}

/**
 * Perform a review action: approve, reject, or request-revision.
 */
export const performReviewAction = async (workflowId, action, reviewer, comments) => {
  const res = await axios.post(`${API_BASE_URL}/reviews/${workflowId}/${action}`, {
    reviewer,
    comments
  })
  return res.data
}

