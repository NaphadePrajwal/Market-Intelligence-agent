from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Dict, Any, Optional

from app.export import trigger_export, get_export_history, get_export_record, record_download

router = APIRouter()

class ExportRequest(BaseModel):
    workflow_id: str
    settings: Optional[Dict[str, Any]] = None

@router.post("/{format}")
def export_report(format: str, request: ExportRequest):
    """
    Trigger an export for the specified format.
    Supported formats: pdf, docx, pptx, html, markdown, csv, excel
    """
    valid_formats = ['pdf', 'docx', 'pptx', 'html', 'markdown', 'csv', 'excel', 'xlsx']
    if format not in valid_formats:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")
        
    try:
        result = trigger_export(request.workflow_id, format, request.settings)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/history/list")
def list_exports():
    """
    Get the history of all exports.
    """
    return get_export_history()

@router.get("/download/{export_id}")
def download_export(export_id: str):
    """
    Download a generated export file.
    """
    record = get_export_record(export_id)
    if not record:
        raise HTTPException(status_code=404, detail="Export not found")
        
    if record['status'] != 'completed':
        raise HTTPException(status_code=400, detail=f"Export is not completed. Current status: {record['status']}")
        
    file_path = record['file_path']
    import os
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File has been deleted from server.")
        
    # Increment download count
    record_download(export_id)
    
    filename = os.path.basename(file_path)
    return FileResponse(file_path, filename=filename)
