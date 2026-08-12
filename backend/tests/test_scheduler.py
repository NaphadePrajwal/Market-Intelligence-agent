import pytest
from app.api.scheduler import TemplateCreate, ScheduleCreate
from app.services import scheduler_service
from app.db.scheduler_db import get_scheduler_db_connection

def test_template_crud():
    # Create template
    data = TemplateCreate(
        name="Test Template",
        description="A test template",
        query="Test query",
        configuration={"key": "value"},
        tags=["test"]
    )
    
    template = scheduler_service.create_template(data.model_dump())
    assert template["name"] == "Test Template"
    assert template["query"] == "Test query"
    
    template_id = template["id"]
    
    # Get templates
    templates = scheduler_service.get_templates()
    assert any(t["id"] == template_id for t in templates)
    
    # Create schedule for template
    schedule_data = ScheduleCreate(
        template_id=template_id,
        trigger_type="interval",
        interval_seconds=3600
    )
    schedule = scheduler_service.create_schedule(schedule_data.model_dump())
    assert schedule["template_id"] == template_id
    assert schedule["trigger_type"] == "interval"
    
    # Get schedules
    schedules = scheduler_service.get_schedules()
    assert any(s["id"] == schedule["id"] for s in schedules)
    
    # Delete template (should cascade delete schedule)
    scheduler_service.delete_template(template_id)
    
    templates_after = scheduler_service.get_templates()
    assert not any(t["id"] == template_id for t in templates_after)
