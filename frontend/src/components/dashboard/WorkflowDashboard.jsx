import React, { useState } from 'react'
import WorkflowHeader from './WorkflowHeader'
import MetricsCards from './MetricsCards'
import PlannerCard from './PlannerCard'
import WorkflowTimeline from './WorkflowTimeline'
import AgentPanel from './AgentPanel'
import ExecutionLogs from './ExecutionLogs'
import ReportViewer from './ReportViewer'
import TaskDetailsDrawer from './TaskDetailsDrawer'

export default function WorkflowDashboard({ summary, tasks, logs, metrics }) {
  const [selectedTaskId, setSelectedTaskId] = useState(null)
  const isDone = summary?.workflow_status === 'completed'

  return (
    <div className="flex flex-col gap-6 animate-fade-in">
      <WorkflowHeader summary={summary} />
      
      {metrics && <MetricsCards metrics={metrics} />}
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Timeline & Planner */}
        <div className="lg:col-span-1 flex flex-col gap-6">
          {summary && <PlannerCard summary={summary} metrics={metrics} tasks={tasks} />}
          {tasks && (
            <WorkflowTimeline 
              tasks={tasks.tasks || []} 
              onSelectTask={(id) => setSelectedTaskId(id)} 
              selectedTaskId={selectedTaskId}
            />
          )}
        </div>
        
        {/* Right Column: Agents & Logs */}
        <div className="lg:col-span-2 flex flex-col gap-6">
          {metrics && tasks && <AgentPanel metrics={metrics} tasks={tasks.tasks || []} />}
          {logs && <ExecutionLogs logs={logs} />}
        </div>
      </div>
      
      {/* Report appears at the bottom once complete */}
      {isDone && <ReportViewer workflowId={summary.workflow_id} />}

      {/* Task Drawer */}
      <TaskDetailsDrawer 
        taskId={selectedTaskId} 
        tasks={tasks?.tasks || []} 
        onClose={() => setSelectedTaskId(null)} 
      />
    </div>
  )
}
