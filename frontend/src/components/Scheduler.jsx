import React, { useState, useEffect } from 'react'
import axios from 'axios'

export default function Scheduler() {
  const [schedules, setSchedules] = useState([])
  const [executions, setExecutions] = useState([])
  const [templates, setTemplates] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Form State
  const [templateId, setTemplateId] = useState('')
  const [triggerType, setTriggerType] = useState('interval')
  const [cronExpr, setCronExpr] = useState('*/5 * * * *')
  const [intervalSeconds, setIntervalSeconds] = useState(3600)

  const fetchData = async () => {
    setLoading(true)
    try {
      const [schedRes, execRes, tempRes] = await Promise.all([
        axios.get('http://localhost:8002/api/scheduler/'),
        axios.get('http://localhost:8002/api/scheduler/executions'),
        axios.get('http://localhost:8002/api/templates/')
      ])
      setSchedules(schedRes.data)
      setExecutions(execRes.data)
      setTemplates(tempRes.data)
      if (tempRes.data.length > 0 && !templateId) {
        setTemplateId(tempRes.data[0].id)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!templateId) return
    
    try {
      await axios.post('http://localhost:8002/api/scheduler/', {
        template_id: templateId,
        trigger_type: triggerType,
        cron_expr: triggerType === 'cron' ? cronExpr : null,
        interval_seconds: triggerType === 'interval' ? parseInt(intervalSeconds, 10) : null
      })
      fetchData()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="w-full max-w-6xl mx-auto space-y-8 mt-16 px-4 pb-20">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight bg-gradient-to-r from-white to-white/60 bg-clip-text text-transparent">
            Workflow Scheduler
          </h2>
          <p className="text-muted text-sm mt-1">
            Schedule recurring workflows and view execution history.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-xl text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Schedule Creation Form */}
      <div className="bg-white/5 border border-white/10 rounded-xl p-6">
        <h3 className="text-lg font-medium text-white mb-4">Create Schedule</h3>
        {templates.length === 0 ? (
          <p className="text-muted text-sm">Create a template first.</p>
        ) : (
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-muted mb-1">Select Template</label>
                <select 
                  value={templateId} 
                  onChange={e => setTemplateId(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
                >
                  {templates.map(t => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-muted mb-1">Trigger Type</label>
                <select 
                  value={triggerType} 
                  onChange={e => setTriggerType(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
                >
                  <option value="interval">Interval (Seconds)</option>
                  <option value="cron">Cron Expression</option>
                </select>
              </div>
            </div>
            
            {triggerType === 'interval' ? (
              <div>
                <label className="block text-sm font-medium text-muted mb-1">Interval (Seconds)</label>
                <input 
                  type="number" 
                  value={intervalSeconds} 
                  onChange={e => setIntervalSeconds(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
                  min="60"
                  required
                />
              </div>
            ) : (
              <div>
                <label className="block text-sm font-medium text-muted mb-1">Cron Expression</label>
                <input 
                  type="text" 
                  value={cronExpr} 
                  onChange={e => setCronExpr(e.target.value)}
                  className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
                  placeholder="*/5 * * * *"
                  required
                />
                <p className="text-xs text-muted mt-1">Format: minute hour day month day-of-week</p>
              </div>
            )}
            
            <button 
              type="submit"
              className="px-4 py-2 bg-primary/20 text-primary border border-primary/30 rounded-lg hover:bg-primary/30 transition-colors"
            >
              Add Schedule
            </button>
          </form>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Active Schedules */}
        <div className="space-y-4">
          <h3 className="text-lg font-medium text-white">Active Schedules</h3>
          <div className="bg-black/40 border border-white/10 rounded-xl overflow-hidden">
            <table className="w-full text-left text-sm text-muted">
              <thead className="bg-white/5 border-b border-white/10">
                <tr>
                  <th className="px-4 py-3 font-medium text-white/80">Template ID</th>
                  <th className="px-4 py-3 font-medium text-white/80">Trigger</th>
                  <th className="px-4 py-3 font-medium text-white/80">Config</th>
                  <th className="px-4 py-3 font-medium text-white/80">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {schedules.map(s => (
                  <tr key={s.id} className="hover:bg-white/5">
                    <td className="px-4 py-3 font-mono text-xs">{s.template_id.substring(0,8)}...</td>
                    <td className="px-4 py-3">{s.trigger_type}</td>
                    <td className="px-4 py-3 font-mono">{s.trigger_type === 'cron' ? s.cron_expr : `${s.interval_seconds}s`}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                        s.status === 'active' ? 'bg-green-500/10 text-green-400' : 'bg-yellow-500/10 text-yellow-400'
                      }`}>
                        {s.status}
                      </span>
                    </td>
                  </tr>
                ))}
                {schedules.length === 0 && (
                  <tr>
                    <td colSpan="4" className="px-4 py-8 text-center text-muted">No active schedules</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Execution History */}
        <div className="space-y-4">
          <h3 className="text-lg font-medium text-white">Execution History</h3>
          <div className="bg-black/40 border border-white/10 rounded-xl overflow-hidden h-[400px] overflow-y-auto">
             <table className="w-full text-left text-sm text-muted">
              <thead className="bg-white/5 border-b border-white/10 sticky top-0">
                <tr>
                  <th className="px-4 py-3 font-medium text-white/80">Time</th>
                  <th className="px-4 py-3 font-medium text-white/80">Source</th>
                  <th className="px-4 py-3 font-medium text-white/80">Status</th>
                  <th className="px-4 py-3 font-medium text-white/80">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {executions.map(e => (
                  <tr key={e.id} className="hover:bg-white/5">
                    <td className="px-4 py-3">{new Date(e.start_time).toLocaleTimeString()}</td>
                    <td className="px-4 py-3 capitalize">{e.execution_source}</td>
                    <td className="px-4 py-3">
                      <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${
                        e.status === 'completed' ? 'bg-green-500/10 text-green-400' : 
                        e.status === 'running' ? 'bg-blue-500/10 text-blue-400' :
                        e.status === 'failed' ? 'bg-red-500/10 text-red-400' :
                        'bg-white/10 text-white/70'
                      }`}>
                        {e.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">{e.duration_s ? `${e.duration_s.toFixed(1)}s` : '-'}</td>
                  </tr>
                ))}
                {executions.length === 0 && (
                  <tr>
                    <td colSpan="4" className="px-4 py-8 text-center text-muted">No history found</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
