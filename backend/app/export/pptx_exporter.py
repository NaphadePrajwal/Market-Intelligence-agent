import os
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState
from pptx import Presentation

class PPTXExporter(BaseExporter):
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.pptx"
        filepath = os.path.join(self.output_dir, filename)
        
        prs = Presentation()
        
        # 1. Title Slide
        title_slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(title_slide_layout)
        title = slide.shapes.title
        subtitle = slide.placeholders[1]
        
        topic = state.metadata.get("topic", "Untitled Report")
        title.text = topic
        subtitle.text = f"Workflow ID: {workflow_id}\nGenerated: {state.created_at.strftime('%Y-%m-%d %H:%M')}"
        
        # 2. Main Content Slides
        report_text = state.research_results or "No report generated."
        
        # Super naive parser for PPTX: create a new slide for each heading
        bullet_slide_layout = prs.slide_layouts[1]
        current_slide = prs.slides.add_slide(bullet_slide_layout)
        current_slide.shapes.title.text = "Executive Summary"
        tf = current_slide.shapes.placeholders[1].text_frame
        
        paragraphs = report_text.split('\n\n')
        for p in paragraphs:
            if p.startswith('#'):
                current_slide = prs.slides.add_slide(bullet_slide_layout)
                current_slide.shapes.title.text = p.strip('# ')
                tf = current_slide.shapes.placeholders[1].text_frame
            else:
                if len(tf.text) == 0:
                    tf.text = p
                else:
                    p_element = tf.add_paragraph()
                    p_element.text = p
                    p_element.level = 0
                    
        # 3. Metadata Slide
        meta_slide = prs.slides.add_slide(bullet_slide_layout)
        meta_slide.shapes.title.text = "Metadata"
        tf = meta_slide.shapes.placeholders[1].text_frame
        tf.text = f"Status: {state.workflow_status.value}"
        if state.performance_metrics:
            p_element = tf.add_paragraph()
            p_element.text = f"Duration: {state.performance_metrics.get('total_duration_s', 'N/A')}s"
            
        prs.save(filepath)
        
        return filepath
        
from .export_service import register_exporter
register_exporter('pptx', PPTXExporter)
