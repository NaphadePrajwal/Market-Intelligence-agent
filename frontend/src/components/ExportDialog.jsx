import React, { useState } from 'react';
import { Download, X } from 'lucide-react';

export default function ExportDialog({ workflowId, onClose }) {
  const [selectedFormat, setSelectedFormat] = useState('pdf');
  const [isExporting, setIsExporting] = useState(false);
  const [exportResult, setExportResult] = useState(null);
  const [error, setError] = useState(null);

  const formats = [
    { id: 'pdf', name: 'PDF Document', ext: '.pdf' },
    { id: 'docx', name: 'Word Document', ext: '.docx' },
    { id: 'pptx', name: 'PowerPoint', ext: '.pptx' },
    { id: 'html', name: 'HTML Webpage', ext: '.html' },
    { id: 'markdown', name: 'Markdown', ext: '.md' },
    { id: 'csv', name: 'CSV Table', ext: '.csv' },
    { id: 'excel', name: 'Excel Workbook', ext: '.xlsx' },
  ];

  const handleExport = async () => {
    setIsExporting(true);
    setError(null);
    try {
      const response = await fetch(`/api/export/${selectedFormat}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ workflow_id: workflowId }),
      });
      
      if (!response.ok) {
        throw new Error(await response.text());
      }
      
      const data = await response.json();
      setExportResult(data);
      
      // If we had websockets we'd listen. For now we just poll or tell user it's in history.
      setTimeout(() => {
          // Poll once after 3s to see if done
          fetch(`/api/export/history/list`)
            .then(res => res.json())
            .then(list => {
                const myExport = list.find(e => e.id === data.export_id);
                if (myExport && myExport.status === 'completed') {
                    setExportResult({...data, status: 'completed'});
                }
            })
      }, 3000);
      
    } catch (err) {
      setError(err.message);
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-[#1C1C1E] border border-white/10 rounded-2xl p-6 w-full max-w-md shadow-2xl relative">
        <button 
          onClick={onClose}
          className="absolute top-4 right-4 p-2 text-white/50 hover:text-white rounded-lg hover:bg-white/10 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
        
        <h3 className="text-xl font-bold text-white mb-6 flex items-center gap-2">
          <Download className="w-5 h-5 text-blue-400" />
          Export Report
        </h3>

        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-white/70 mb-2">
              Select Format
            </label>
            <div className="grid grid-cols-2 gap-3">
              {formats.map(f => (
                <button
                  key={f.id}
                  onClick={() => setSelectedFormat(f.id)}
                  className={`p-3 text-left border rounded-xl transition-all ${
                    selectedFormat === f.id 
                      ? 'bg-blue-500/20 border-blue-500/50 text-blue-400' 
                      : 'bg-white/5 border-white/10 text-white/70 hover:bg-white/10 hover:border-white/20'
                  }`}
                >
                  <div className="font-medium">{f.name}</div>
                  <div className="text-xs opacity-50">{f.ext}</div>
                </button>
              ))}
            </div>
          </div>
          
          {error && (
             <div className="p-3 bg-red-500/20 border border-red-500/50 rounded-xl text-red-400 text-sm">
                {error}
             </div>
          )}
          
          {exportResult && (
             <div className="p-3 bg-green-500/20 border border-green-500/50 rounded-xl text-green-400 text-sm flex flex-col gap-2">
                <div>Export initiated! (ID: {exportResult.export_id.slice(0,8)}...)</div>
                {exportResult.status === 'completed' ? (
                   <a 
                     href={`/api/export/download/${exportResult.export_id}`}
                     className="bg-green-500/20 text-green-400 px-3 py-1.5 rounded-lg text-center font-medium hover:bg-green-500/30 transition-colors"
                     download
                   >
                      Download File
                   </a>
                ) : (
                   <div className="text-white/50 text-xs">Processing... Check the Export Dashboard.</div>
                )}
             </div>
          )}

          <div className="pt-4 border-t border-white/10 flex justify-end gap-3">
            <button
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-white/70 hover:text-white font-medium transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleExport}
              disabled={isExporting}
              className="px-4 py-2 bg-blue-500 hover:bg-blue-600 disabled:opacity-50 text-white rounded-xl font-medium transition-colors flex items-center gap-2"
            >
              {isExporting ? (
                <>
                  <div className="w-4 h-4 border-2 border-white/20 border-t-white rounded-full animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Download className="w-4 h-4" />
                  Export
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
