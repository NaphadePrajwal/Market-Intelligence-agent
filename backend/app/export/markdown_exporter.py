import os
import json
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState

class MarkdownExporter(BaseExporter):
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.md"
        filepath = os.path.join(self.output_dir, filename)
        
        lines = []
        
        # 1. Cover Page / Title
        topic = state.metadata.get("topic", "Untitled Report")
        lines.append(f"# {topic}")
        lines.append(f"**Generated Date:** {state.created_at.strftime('%Y-%m-%d %H:%M')}")
        lines.append(f"**Workflow ID:** {workflow_id}")
        lines.append("")
        
        # 2. Executive Summary (from report if it exists, otherwise placeholder)
        report = state.research_results or "No report generated."
        lines.append(report)
        lines.append("")
        
        # 3. Reflection Results
        lines.append("## Reflection Results")
        if state.analytics:
            lines.append(f"- **Reflection Score:** {state.analytics.get('avg_reflection_score', 'N/A')}")
        lines.append(f"- **Revision Count:** {len(state.errors)}")
        lines.append("")
        
        # 4. Metadata
        lines.append("## Metadata")
        lines.append(f"- **Execution Time:** {state.performance_metrics.get('total_duration_s', 'N/A')}s")
        lines.append(f"- **Status:** {state.workflow_status.value}")
        lines.append("")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            
        return filepath
        
# Register implicitly
from .export_service import register_exporter
register_exporter('markdown', MarkdownExporter)
