import os
import pandas as pd
from .base_exporter import BaseExporter
from app.models.workflow import WorkflowState

class SpreadsheetExporter(BaseExporter):
    def __init__(self, output_dir: str, format_type: str = 'csv'):
        super().__init__(output_dir)
        self.format_type = format_type
        
    def export(self, workflow_id: str, state: WorkflowState, custom_settings: dict = None) -> str:
        filename = f"report_{workflow_id}.{self.format_type}"
        filepath = os.path.join(self.output_dir, filename)
        
        # A spreadsheet representation of a text report isn't extremely logical unless we're exporting data.
        # So we'll export the Metadata, Verification Results, and Reflection Results as tables.
        
        data = []
        
        # Row 1: Workflow ID
        data.append({"Category": "Metadata", "Key": "Workflow ID", "Value": workflow_id})
        data.append({"Category": "Metadata", "Key": "Topic", "Value": state.metadata.get("topic", "Untitled")})
        data.append({"Category": "Metadata", "Key": "Created At", "Value": state.created_at.strftime('%Y-%m-%d %H:%M')})
        data.append({"Category": "Metadata", "Key": "Status", "Value": state.workflow_status.value})
        
        if state.performance_metrics:
            data.append({"Category": "Performance", "Key": "Total Duration (s)", "Value": state.performance_metrics.get("total_duration_s")})
            
        if state.analytics:
            data.append({"Category": "Analytics", "Key": "Reflection Score", "Value": state.analytics.get("avg_reflection_score")})
            
        df = pd.DataFrame(data)
        
        if self.format_type == 'csv':
            df.to_csv(filepath, index=False)
        elif self.format_type == 'xlsx':
            df.to_excel(filepath, index=False)
            
        return filepath

class CSVExporter(SpreadsheetExporter):
    def __init__(self, output_dir: str):
        super().__init__(output_dir, 'csv')

class ExcelExporter(SpreadsheetExporter):
    def __init__(self, output_dir: str):
        super().__init__(output_dir, 'xlsx')

from .export_service import register_exporter
register_exporter('csv', CSVExporter)
register_exporter('excel', ExcelExporter)
register_exporter('xlsx', ExcelExporter)
