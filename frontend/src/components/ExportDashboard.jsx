import React, { useState, useEffect } from 'react';
import { Download, FileText, CheckCircle2, XCircle, Clock, File } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

export default function ExportDashboard() {
  const [history, setHistory] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    fetchHistory();
    const interval = setInterval(fetchHistory, 10000);
    return () => clearInterval(interval);
  }, []);

  const fetchHistory = async () => {
    try {
      const res = await fetch('/api/export/history/list');
      if (res.ok) {
        const data = await res.json();
        setHistory(data);
      }
    } catch (e) {
      console.error("Failed to fetch export history", e);
    } finally {
      setIsLoading(false);
    }
  };

  // Compute stats
  const totalExports = history.length;
  const completedExports = history.filter(h => h.status === 'completed').length;
  const failedExports = history.filter(h => h.status === 'failed').length;
  
  // Format distribution for chart
  const formatCounts = history.reduce((acc, curr) => {
    acc[curr.format] = (acc[curr.format] || 0) + 1;
    return acc;
  }, {});
  
  const chartData = Object.keys(formatCounts).map(format => ({
    name: format.toUpperCase(),
    count: formatCounts[format]
  }));

  const getFormatIcon = (format) => {
    switch (format) {
      case 'pdf': return <div className="p-2 bg-red-500/20 text-red-400 rounded-lg"><FileText className="w-5 h-5" /></div>;
      case 'docx': return <div className="p-2 bg-blue-500/20 text-blue-400 rounded-lg"><FileText className="w-5 h-5" /></div>;
      case 'pptx': return <div className="p-2 bg-orange-500/20 text-orange-400 rounded-lg"><FileText className="w-5 h-5" /></div>;
      case 'excel':
      case 'xlsx': 
      case 'csv': return <div className="p-2 bg-emerald-500/20 text-emerald-400 rounded-lg"><File className="w-5 h-5" /></div>;
      default: return <div className="p-2 bg-gray-500/20 text-gray-400 rounded-lg"><File className="w-5 h-5" /></div>;
    }
  };

  if (isLoading) {
    return <div className="flex-1 flex items-center justify-center text-white/50">Loading export history...</div>;
  }

  return (
    <div className="flex-1 overflow-y-auto p-8">
      <div className="max-w-6xl mx-auto space-y-8">
        
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold text-white mb-2">Export Dashboard</h1>
            <p className="text-white/60">Monitor and manage all document generation across the platform.</p>
          </div>
        </div>

        {/* Metrics Overview */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6">
            <div className="text-white/50 text-sm font-medium mb-2">Total Exports</div>
            <div className="text-3xl font-bold text-white">{totalExports}</div>
          </div>
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6">
            <div className="text-white/50 text-sm font-medium mb-2 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              Completed
            </div>
            <div className="text-3xl font-bold text-emerald-400">{completedExports}</div>
          </div>
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6">
            <div className="text-white/50 text-sm font-medium mb-2 flex items-center gap-2">
              <XCircle className="w-4 h-4 text-red-400" />
              Failed
            </div>
            <div className="text-3xl font-bold text-red-400">{failedExports}</div>
          </div>
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6">
            <div className="text-white/50 text-sm font-medium mb-2 flex items-center gap-2">
              <Clock className="w-4 h-4 text-blue-400" />
              Success Rate
            </div>
            <div className="text-3xl font-bold text-blue-400">
              {totalExports > 0 ? Math.round((completedExports / totalExports) * 100) : 0}%
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Format Distribution Chart */}
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6 lg:col-span-1">
            <h2 className="text-lg font-semibold text-white mb-6">Format Distribution</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="name" stroke="#ffffff40" fontSize={12} tickLine={false} axisLine={false} />
                  <YAxis stroke="#ffffff40" fontSize={12} tickLine={false} axisLine={false} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#1C1C1E', borderColor: '#ffffff20', borderRadius: '8px' }}
                    itemStyle={{ color: '#fff' }}
                  />
                  <Bar dataKey="count" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Export History List */}
          <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl overflow-hidden lg:col-span-2 flex flex-col">
            <div className="p-6 border-b border-white/10">
              <h2 className="text-lg font-semibold text-white">Recent Exports</h2>
            </div>
            
            <div className="flex-1 overflow-y-auto">
              {history.length === 0 ? (
                <div className="p-8 text-center text-white/50">No exports found.</div>
              ) : (
                <div className="divide-y divide-white/10">
                  {history.map((record) => (
                    <div key={record.id} className="p-4 hover:bg-white/5 transition-colors flex items-center justify-between">
                      <div className="flex items-center gap-4">
                        {getFormatIcon(record.format)}
                        <div>
                          <div className="text-white font-medium flex items-center gap-2">
                            {record.format.toUpperCase()} Document
                            {record.status === 'completed' && <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-emerald-500/20 text-emerald-400">Ready</span>}
                            {record.status === 'failed' && <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-red-500/20 text-red-400">Failed</span>}
                            {record.status === 'processing' && <span className="px-2 py-0.5 rounded text-[10px] font-medium bg-blue-500/20 text-blue-400">Processing</span>}
                          </div>
                          <div className="text-xs text-white/50 mt-1 font-mono">
                            WF: {record.workflow_id}
                          </div>
                        </div>
                      </div>
                      
                      <div className="flex items-center gap-6">
                        <div className="text-right">
                          <div className="text-sm text-white/70">
                            {new Date(record.generated_at).toLocaleString()}
                          </div>
                          <div className="text-xs text-white/40 mt-1">
                            {record.file_size ? `${(record.file_size / 1024).toFixed(1)} KB` : '--'} • {record.download_count} DLs
                          </div>
                        </div>
                        
                        {record.status === 'completed' ? (
                          <a 
                            href={`/api/export/download/${record.id}`}
                            className="p-2 bg-blue-500/20 text-blue-400 hover:bg-blue-500 hover:text-white rounded-xl transition-colors"
                            title="Download"
                            download
                          >
                            <Download className="w-5 h-5" />
                          </a>
                        ) : (
                          <div className="p-2 w-9 h-9" />
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>

      </div>
    </div>
  );
}
