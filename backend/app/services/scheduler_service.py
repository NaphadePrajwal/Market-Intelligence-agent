import os
import uuid
import json
import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.db.scheduler_db import get_scheduler_db_connection
from app.execution.workflow_runner import start_dynamic_research_graph, _run_graph_streaming
import threading

logger = logging.getLogger(__name__)

# Global singleton scheduler
scheduler = AsyncIOScheduler(timezone="UTC")

def start_scheduler():
    """Starts the APScheduler instance."""
    if not scheduler.running:
        scheduler.start()
        logger.info("APScheduler started.")
        _load_active_schedules()

def _load_active_schedules():
    """Loads all active schedules from the DB and adds them to APScheduler on startup."""
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM schedules WHERE status = 'active'")
        schedules = cursor.fetchall()
        for s in schedules:
            _add_job_to_scheduler(dict(s))
    except Exception as e:
        logger.error(f"Error loading active schedules: {e}")
    finally:
        conn.close()

def _add_job_to_scheduler(schedule_record: dict):
    """Registers a schedule record as an APScheduler job."""
    schedule_id = schedule_record["id"]
    template_id = schedule_record["template_id"]
    trigger_type = schedule_record["trigger_type"]
    
    # Remove existing job if any
    if scheduler.get_job(schedule_id):
        scheduler.remove_job(schedule_id)
        
    if trigger_type == "interval":
        scheduler.add_job(
            _execute_scheduled_template,
            "interval",
            seconds=schedule_record["interval_seconds"],
            id=schedule_id,
            args=[template_id, schedule_id, "scheduled"]
        )
    elif trigger_type == "cron":
        parts = schedule_record["cron_expr"].split(" ")
        scheduler.add_job(
            _execute_scheduled_template,
            "cron",
            minute=parts[0],
            hour=parts[1],
            day=parts[2],
            month=parts[3],
            day_of_week=parts[4],
            id=schedule_id,
            args=[template_id, schedule_id, "scheduled"]
        )

def _execute_scheduled_template(template_id: str, schedule_id: str = None, source: str = "manual"):
    """
    Called by APScheduler when a trigger fires, or called directly for manual execution.
    Fetches the template, creates a WorkflowState, and runs the dynamic graph in a background thread.
    """
    logger.info(f"Executing template {template_id} from source {source}")
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM workflow_templates WHERE id = ?", (template_id,))
        template = cursor.fetchone()
        
        if not template:
            logger.error(f"Template {template_id} not found.")
            return
            
        topic = template["query"]
        
        # Start the workflow and get the workflow_id back
        workflow_id = start_dynamic_research_graph(topic)
        
        # Inject template details into the state registry 
        from app.execution.workflow_runner import get_dynamic_workflow, _register_dynamic_workflow
        state = get_dynamic_workflow(workflow_id)
        if state:
            updated = state.model_copy(update={
                "template_id": template_id,
                "template_name": template["name"],
                "trigger_type": "scheduled" if schedule_id else "manual",
                "schedule_id": schedule_id,
                "execution_source": source
            })
            _register_dynamic_workflow(updated)
            
            # Log execution history (start)
            exec_id = str(uuid.uuid4())
            cursor.execute('''
                INSERT INTO execution_history (
                    id, schedule_id, template_id, workflow_id, execution_source, status
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (exec_id, schedule_id, template_id, workflow_id, source, "running"))
            conn.commit()
            
            # Run in a background thread (avoids asyncio event loop conflicts)
            t = threading.Thread(target=_run_graph_streaming, args=(workflow_id,), daemon=True)
            t.start()
            
    except Exception as e:
        logger.error(f"Error executing template {template_id}: {e}")
    finally:
        conn.close()


# -- Template CRUD Operations --

def create_template(data: dict) -> dict:
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        t_id = str(uuid.uuid4())
        # SQLite does not support RETURNING *, so we insert then select
        cursor.execute('''
            INSERT INTO workflow_templates (
                id, name, description, query, configuration, tags
            ) VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            t_id, data.get("name"), data.get("description"), data.get("query"),
            json.dumps(data.get("configuration", {})), json.dumps(data.get("tags", []))
        ))
        conn.commit()
        cursor.execute("SELECT * FROM workflow_templates WHERE id = ?", (t_id,))
        return dict(cursor.fetchone())
    finally:
        conn.close()

def get_templates() -> list:
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        # SQLite: use 0 instead of FALSE
        cursor.execute("SELECT * FROM workflow_templates WHERE is_archived = 0 ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

def delete_template(template_id: str):
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM workflow_templates WHERE id = ?", (template_id,))
        conn.commit()
    finally:
        conn.close()

# -- Schedule CRUD Operations --

def create_schedule(data: dict) -> dict:
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        s_id = str(uuid.uuid4())
        # SQLite: no RETURNING *, insert then select
        cursor.execute('''
            INSERT INTO schedules (
                id, template_id, trigger_type, cron_expr, interval_seconds
            ) VALUES (?, ?, ?, ?, ?)
        ''', (
            s_id, data.get("template_id"), data.get("trigger_type"),
            data.get("cron_expr"), data.get("interval_seconds")
        ))
        conn.commit()
        cursor.execute("SELECT * FROM schedules WHERE id = ?", (s_id,))
        schedule_rec = dict(cursor.fetchone())
        
        # Add to APScheduler
        _add_job_to_scheduler(schedule_rec)
        
        return schedule_rec
    finally:
        conn.close()

def get_schedules() -> list:
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM schedules ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

def run_template_manually(template_id: str):
    _execute_scheduled_template(template_id, source="manual")

def get_execution_history(template_id: str = None) -> list:
    conn = get_scheduler_db_connection()
    try:
        cursor = conn.cursor()
        if template_id:
            cursor.execute("SELECT * FROM execution_history WHERE template_id = ? ORDER BY start_time DESC", (template_id,))
        else:
            cursor.execute("SELECT * FROM execution_history ORDER BY start_time DESC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()
