import os
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState
from docx import Document
from docx.shared import Inches

class DOCXExporter(BaseExporter):
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.docx"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = Document()
        
        # 1. Cover Page
        topic = state.metadata.get("topic", "Untitled Report")
        doc.add_heading(topic, 0)
        doc.add_paragraph(f"Workflow ID: {workflow_id}")
        doc.add_paragraph(f"Generated: {state.created_at.strftime('%Y-%m-%d %H:%M')}")
        doc.add_page_break()
        
        # 2. Main Report
        report_text = state.research_results or "No report generated."
        paragraphs = report_text.split('\n\n')
        for p in paragraphs:
            if p.startswith('# '):
                doc.add_heading(p.strip('# '), level=1)
            elif p.startswith('## '):
                doc.add_heading(p.strip('# '), level=2)
            elif p.startswith('### '):
                doc.add_heading(p.strip('# '), level=3)
            else:
                doc.add_paragraph(p)
                
        doc.add_page_break()
        
        # 3. Metadata
        doc.add_heading("Metadata", level=1)
        doc.add_paragraph(f"Status: {state.workflow_status.value}")
        if state.performance_metrics:
            doc.add_paragraph(f"Duration: {state.performance_metrics.get('total_duration_s', 'N/A')}s")
        
        doc.save(filepath)
        
        return filepath
        
from .export_service import register_exporter
register_exporter('docx', DOCXExporter)
