import os
import markdown
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState

class HTMLExporter(BaseExporter):
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.html"
        filepath = os.path.join(self.output_dir, filename)
        
        # We reuse the markdown logic, but just compile it to HTML
        # In a real app we'd use Jinja2 to render this inside a nice HTML wrapper
        from .markdown_exporter import MarkdownExporter
        temp_md_path = os.path.join(self.output_dir, f"temp_{workflow_id}.md")
        md_exporter = MarkdownExporter(self.output_dir)
        md_exporter.export(workflow_id, state, custom_settings)
        
        with open(temp_md_path, "r", encoding="utf-8") as f:
            md_text = f.read()
            
        html_content = markdown.markdown(md_text, extensions=['extra', 'tables', 'toc'])
        
        full_html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{state.metadata.get("topic", "Report")}</title>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; max-width: 800px; margin: 0 auto; padding: 20px; }}
        table {{ border-collapse: collapse; width: 100%; margin-bottom: 20px; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        h1, h2, h3 {{ color: #333; }}
        .metadata {{ background: #f9f9f9; padding: 15px; border-radius: 5px; margin-top: 40px; }}
    </style>
</head>
<body>
    {html_content}
</body>
</html>"""

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(full_html)
            
        # cleanup temp
        try:
            os.remove(temp_md_path)
        except:
            pass
            
        return filepath
        
from .export_service import register_exporter
register_exporter('html', HTMLExporter)
