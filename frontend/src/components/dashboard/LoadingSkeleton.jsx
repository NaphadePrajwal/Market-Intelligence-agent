import React from 'react'

export default function LoadingSkeleton() {
  return (
    <div className="animate-pulse space-y-8 w-full max-w-7xl mx-auto px-6 py-8">
      {/* Header Skeleton */}
      <div className="h-24 bg-white/5 rounded-2xl w-full" />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Content Skeleton */}
        <div className="col-span-2 space-y-6">
          <div className="h-64 bg-white/5 rounded-2xl w-full" />
          <div className="h-96 bg-white/5 rounded-2xl w-full" />
        </div>

        {/* Sidebar Skeleton */}
        <div className="space-y-6">
          <div className="h-48 bg-white/5 rounded-2xl w-full" />
          <div className="h-80 bg-white/5 rounded-2xl w-full" />
        </div>
      </div>
    </div>
  )
}
