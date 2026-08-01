import React from 'react'
import { AlertCircle } from 'lucide-react'

export default function ErrorState({ error, onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center p-8 rounded-2xl bg-red-500/10 border border-red-500/20 text-center animate-fade-in-up">
      <AlertCircle size={48} className="text-red-400 mb-4" />
      <h3 className="text-xl font-display font-semibold text-white mb-2">Workflow Error</h3>
      <p className="text-red-200 mb-6">{error || 'An unexpected error occurred while fetching the workflow.'}</p>
      {onRetry && (
        <button 
          onClick={onRetry}
          className="px-6 py-2 bg-red-500 hover:bg-red-600 text-white font-medium rounded-xl transition-colors"
        >
          Try Again
        </button>
      )}
    </div>
  )
}
