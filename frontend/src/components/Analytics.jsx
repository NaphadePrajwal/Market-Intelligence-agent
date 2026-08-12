import React, { useEffect, useState } from 'react';
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, Legend, ResponsiveContainer,
  LineChart, Line 
} from 'recharts';

export default function Analytics() {
  const [overview, setOverview] = useState(null);
  const [workflows, setWorkflows] = useState([]);
  const [agents, setAgents] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchAnalytics = async () => {
      try {
        setLoading(true);
        const [overviewRes, workflowsRes, agentsRes, recsRes] = await Promise.all([
          fetch('http://localhost:8002/api/analytics/overview'),
          fetch('http://localhost:8002/api/analytics/workflows'),
          fetch('http://localhost:8002/api/analytics/agents'),
          fetch('http://localhost:8002/api/analytics/recommendations')
        ]);
        
        if (!overviewRes.ok) throw new Error('Failed to fetch overview');
        
        setOverview(await overviewRes.json());
        setWorkflows(await workflowsRes.json());
        setAgents(await agentsRes.json());
        setRecommendations(await recsRes.json());
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchAnalytics();
  }, []);

  if (loading) return <div className="p-8 text-muted">Loading Analytics Engine...</div>;
  if (error) return <div className="p-8 text-red-500">Error: {error}</div>;

  return (
    <div className="p-8 text-white space-y-8 animate-fade-in max-w-7xl mx-auto">
      <div className="flex justify-between items-end">
        <div>
          <h2 className="text-3xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-white to-white/60">
            Autonomous Analytics & Learning
          </h2>
          <p className="text-muted mt-2">Continuous workflow intelligence and performance optimization.</p>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-5 shadow-2xl">
          <p className="text-sm text-muted font-medium uppercase tracking-wider mb-1">Today's Workflows</p>
          <div className="text-3xl font-bold">{overview?.today_workflows || 0}</div>
          <p className="text-xs text-muted mt-2">Total: {overview?.total_workflows || 0}</p>
        </div>
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-5 shadow-2xl">
          <p className="text-sm text-muted font-medium uppercase tracking-wider mb-1">Avg Execution</p>
          <div className="text-3xl font-bold">{(overview?.avg_workflow_time || 0).toFixed(1)}s</div>
        </div>
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-5 shadow-2xl">
          <p className="text-sm text-muted font-medium uppercase tracking-wider mb-1">Approval Rate</p>
          <div className="text-3xl font-bold">{(overview?.approval_rate || 0).toFixed(0)}%</div>
        </div>
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-5 shadow-2xl">
          <p className="text-sm text-muted font-medium uppercase tracking-wider mb-1">Top Agent</p>
          <div className="text-xl font-bold uppercase text-emerald-400 mt-2">{overview?.best_agent}</div>
        </div>
      </div>

      {/* Autonomous Recommendations */}
      {recommendations.length > 0 && (
        <div className="bg-blue-500/10 border border-blue-500/20 rounded-xl p-6">
          <h3 className="text-lg font-semibold text-blue-400 mb-4 flex items-center gap-2">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2v4"/><path d="M12 18v4"/><path d="M4.93 4.93l2.83 2.83"/><path d="M16.24 16.24l2.83 2.83"/><path d="M2 12h4"/><path d="M18 12h4"/><path d="M4.93 19.07l2.83-2.83"/><path d="M16.24 7.76l2.83-2.83"/></svg>
            Autonomous Recommendations
          </h3>
          <ul className="space-y-2">
            {recommendations.map((rec, i) => (
              <li key={i} className="flex gap-3 items-start text-sm text-blue-100">
                <span className="text-blue-500 mt-1">•</span>
                {rec}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-6">
          <h3 className="text-lg font-medium mb-6">Workflow Execution Time Trend</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={workflows.slice().reverse()}>
                <CartesianGrid strokeDasharray="3 3" stroke="#333" />
                <XAxis dataKey="topic" stroke="#888" tickFormatter={(val) => val ? val.substring(0,10)+'...' : ''} />
                <YAxis stroke="#888" />
                <RechartsTooltip contentStyle={{ backgroundColor: '#111', borderColor: '#333' }} />
                <Legend />
                <Line type="monotone" dataKey="execution_time_s" name="Duration (s)" stroke="#8b5cf6" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
        
        <div className="bg-surface-elevated border border-white/10 rounded-xl p-6">
          <h3 className="text-lg font-medium mb-6">Agent Success Rate vs Latency</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={agents}>
                <CartesianGrid strokeDasharray="3 3" stroke="#333" />
                <XAxis dataKey="agent_type" stroke="#888" />
                <YAxis stroke="#888" yAxisId="left" orientation="left" />
                <YAxis stroke="#888" yAxisId="right" orientation="right" />
                <RechartsTooltip contentStyle={{ backgroundColor: '#111', borderColor: '#333' }} />
                <Legend />
                <Bar yAxisId="left" dataKey="avg_latency" name="Latency (s)" fill="#3b82f6" radius={[4,4,0,0]} />
                <Bar yAxisId="right" dataKey="success_count" name="Successes" fill="#10b981" radius={[4,4,0,0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
