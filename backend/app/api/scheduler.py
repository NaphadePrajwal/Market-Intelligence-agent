from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from app.services import scheduler_service

router = APIRouter(prefix="/api/scheduler", tags=["Scheduler"])
template_router = APIRouter(prefix="/api/templates", tags=["Templates"])

# --- Models ---

class TemplateCreate(BaseModel):
    name: str
    description: Optional[str] = None
    query: str
    configuration: Optional[Dict[str, Any]] = {}
    tags: Optional[List[str]] = []

class ScheduleCreate(BaseModel):
    template_id: str
    trigger_type: str # 'cron' or 'interval'
    cron_expr: Optional[str] = None
    interval_seconds: Optional[int] = None

# --- Template Routes ---

@template_router.post("/")
def create_template(data: TemplateCreate):
    try:
        return scheduler_service.create_template(data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@template_router.get("/")
def get_templates():
    try:
        return scheduler_service.get_templates()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@template_router.delete("/{template_id}")
def delete_template(template_id: str):
    try:
        scheduler_service.delete_template(template_id)
        return {"status": "deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@template_router.post("/{template_id}/run")
def run_template(template_id: str):
    try:
        scheduler_service.run_template_manually(template_id)
        return {"status": "started"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# --- Scheduler Routes ---

@router.post("/")
def create_schedule(data: ScheduleCreate):
    try:
        return scheduler_service.create_schedule(data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/")
def get_schedules():
    try:
        return scheduler_service.get_schedules()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/executions")
def get_executions(template_id: Optional[str] = None):
    try:
        return scheduler_service.get_execution_history(template_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
