import os
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

class PDFExporter(BaseExporter):
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.pdf"
        filepath = os.path.join(self.output_dir, filename)
        
        doc = SimpleDocTemplate(filepath, pagesize=letter)
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            fontSize=24,
            alignment=TA_CENTER,
            spaceAfter=30
        )
        
        story = []
        
        # 1. Cover Page
        topic = state.metadata.get("topic", "Untitled Report")
        story.append(Spacer(1, 150))
        story.append(Paragraph(topic, title_style))
        story.append(Paragraph(f"Workflow ID: {workflow_id}", styles['Normal']))
        story.append(Paragraph(f"Generated: {state.created_at.strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
        story.append(PageBreak())
        
        # 2. Main Report
        report_text = state.research_results or "No report generated."
        # A simple markdown-to-pdf conversion is quite complex natively in reportlab, 
        # so for this architecture we just parse paragraphs by double-newline.
        paragraphs = report_text.split('\n\n')
        for p in paragraphs:
            if p.startswith('#'):
                story.append(Paragraph(p.strip('# '), styles['Heading2']))
            else:
                story.append(Paragraph(p, styles['Normal']))
            story.append(Spacer(1, 12))
            
        story.append(PageBreak())
        
        # 3. Metadata
        story.append(Paragraph("Metadata", styles['Heading1']))
        story.append(Paragraph(f"Status: {state.workflow_status.value}", styles['Normal']))
        if state.performance_metrics:
            story.append(Paragraph(f"Duration: {state.performance_metrics.get('total_duration_s', 'N/A')}s", styles['Normal']))
        
        doc.build(story)
        
        return filepath
        
from .export_service import register_exporter
register_exporter('pdf', PDFExporter)
