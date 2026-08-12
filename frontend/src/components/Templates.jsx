import React, { useState, useEffect } from 'react'
import axios from 'axios'

export default function Templates() {
  const [templates, setTemplates] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  // Form State
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [query, setQuery] = useState('')

  const fetchTemplates = async () => {
    setLoading(true)
    try {
      const res = await axios.get('http://localhost:8002/api/templates/')
      setTemplates(res.data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchTemplates()
  }, [])

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!name || !query) return
    
    try {
      await axios.post('http://localhost:8002/api/templates/', {
        name,
        description,
        query,
        configuration: {},
        tags: []
      })
      setName('')
      setDescription('')
      setQuery('')
      fetchTemplates()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleDelete = async (id) => {
    try {
      await axios.delete(`http://localhost:8002/api/templates/${id}`)
      fetchTemplates()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleRun = async (id) => {
    try {
      await axios.post(`http://localhost:8002/api/templates/${id}/run`)
      alert('Workflow started manually!')
    } catch (err) {
      alert(`Error starting workflow: ${err.message}`)
    }
  }

  return (
    <div className="w-full max-w-6xl mx-auto space-y-8 mt-16 px-4 pb-20">
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-bold tracking-tight bg-gradient-to-r from-white to-white/60 bg-clip-text text-transparent">
            Workflow Templates
          </h2>
          <p className="text-muted text-sm mt-1">
            Create, manage, and execute reusable AI workflow templates.
          </p>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-xl text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Template Creation Form */}
      <div className="bg-white/5 border border-white/10 rounded-xl p-6">
        <h3 className="text-lg font-medium text-white mb-4">Create New Template</h3>
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-muted mb-1">Name</label>
            <input 
              type="text" 
              value={name} 
              onChange={e => setName(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
              placeholder="e.g. Weekly EV Market Update"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-muted mb-1">Description</label>
            <input 
              type="text" 
              value={description} 
              onChange={e => setDescription(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all"
              placeholder="A brief description of this workflow"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-muted mb-1">Research Query</label>
            <textarea 
              value={query} 
              onChange={e => setQuery(e.target.value)}
              className="w-full bg-black/40 border border-white/10 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/50 transition-all h-24 resize-none"
              placeholder="The actual query passed to the AI planner..."
              required
            />
          </div>
          <button 
            type="submit"
            className="px-4 py-2 bg-primary/20 text-primary border border-primary/30 rounded-lg hover:bg-primary/30 transition-colors"
          >
            Create Template
          </button>
        </form>
      </div>

      {/* Template List */}
      <div className="space-y-4">
        <h3 className="text-lg font-medium text-white">Saved Templates</h3>
        {loading ? (
          <p className="text-muted text-sm animate-pulse">Loading templates...</p>
        ) : templates.length === 0 ? (
          <p className="text-muted text-sm">No templates found. Create one above.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {templates.map(t => (
              <div key={t.id} className="bg-black/40 border border-white/10 rounded-xl p-5 hover:border-white/20 transition-all group relative overflow-hidden flex flex-col justify-between">
                <div>
                  <h4 className="text-white font-medium text-lg">{t.name}</h4>
                  <p className="text-muted text-sm mt-1 mb-3 line-clamp-2">{t.description}</p>
                  <div className="bg-black/60 rounded p-2 text-xs font-mono text-white/70 line-clamp-2 border border-white/5">
                    {t.query}
                  </div>
                </div>
                <div className="mt-4 flex gap-2 justify-end">
                   <button 
                      onClick={() => handleRun(t.id)}
                      className="px-3 py-1 bg-green-500/10 text-green-400 border border-green-500/20 hover:bg-green-500/20 rounded-lg text-sm transition-colors"
                    >
                      Run Now
                    </button>
                    <button 
                      onClick={() => handleDelete(t.id)}
                      className="px-3 py-1 bg-red-500/10 text-red-400 border border-red-500/20 hover:bg-red-500/20 rounded-lg text-sm transition-colors"
                    >
                      Delete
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
