import os
import uuid
import logging
from typing import Dict, Any, Type
from datetime import datetime

from app.db.export_db import get_export_db_connection
from app.models.workflow import WorkflowState
from app.execution.workflow_runner import get_dynamic_workflow

from .base_exporter import BaseExporter

logger = logging.getLogger(__name__)

# Registry for exporter classes
_EXPORTERS: Dict[str, Type[BaseExporter]] = {}

def register_exporter(format_name: str, exporter_cls: Type[BaseExporter]):
    _EXPORTERS[format_name] = exporter_cls

def _get_exporter(format_name: str, output_dir: str) -> BaseExporter:
    exporter_cls = _EXPORTERS.get(format_name)
    if not exporter_cls:
        raise ValueError(f"Unsupported export format: {format_name}")
    return exporter_cls(output_dir)

def trigger_export(workflow_id: str, format_name: str, settings: Dict[str, Any] = None) -> dict:
    """
    Triggers an export for a given workflow.
    """
    state = get_dynamic_workflow(workflow_id)
    if not state:
        raise ValueError(f"Workflow {workflow_id} not found in registry.")

    export_id = str(uuid.uuid4())
    conn = get_export_db_connection()
    try:
        cursor = conn.cursor()
        # SQLite: no RETURNING *, use INSERT then SELECT
        cursor.execute('''
            INSERT INTO export_history (id, workflow_id, format, status)
            VALUES (?, ?, ?, ?)
        ''', (export_id, workflow_id, format_name, 'processing'))
        conn.commit()
        
        import threading
        t = threading.Thread(target=_process_export, args=(export_id, workflow_id, format_name, state, settings))
        t.start()
        
        return {"export_id": export_id, "status": "processing"}
        
    finally:
        conn.close()

def _process_export(export_id: str, workflow_id: str, format_name: str, state: WorkflowState, settings: Dict[str, Any]):
    """Background processor for generating the file."""
    conn = get_export_db_connection()
    try:
        from app.main import REPORTS_DIR
        output_dir = os.path.join(str(REPORTS_DIR), "exports")
        
        exporter = _get_exporter(format_name, output_dir)
        file_path = exporter.export(workflow_id, state, settings or {})
        
        file_size = os.path.getsize(file_path) if os.path.exists(file_path) else 0
        
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE export_history 
            SET status = 'completed', file_path = ?, file_size = ?, completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (file_path, file_size, export_id))
        conn.commit()
        
    except Exception as e:
        logger.error(f"Export failed for {export_id}: {e}", exc_info=True)
        try:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE export_history 
                SET status = 'failed', error_details = ?, completed_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (str(e), export_id))
            conn.commit()
        except:
            pass
    finally:
        conn.close()

def get_export_history() -> list:
    conn = get_export_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM export_history ORDER BY generated_at DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

def get_export_record(export_id: str) -> dict:
    conn = get_export_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM export_history WHERE id = ?", (export_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

def record_download(export_id: str):
    conn = get_export_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE export_history SET download_count = download_count + 1 WHERE id = ?", (export_id,))
        conn.commit()
    finally:
        conn.close()
