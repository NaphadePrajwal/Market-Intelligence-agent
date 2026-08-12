import pytest
from app.models.workflow import WorkflowState
from app.models.enums import WorkflowStatus
from app.services.analytics_service import process_workflow_completion
from app.db.analytics_db import get_db_connection

def test_analytics_processing():
    """Test that process_workflow_completion runs and updates state properly."""
    state = WorkflowState(
        topic="Test topic",
        user_query="Test topic",
        workflow_status=WorkflowStatus.COMPLETED
    )
    
    updated_state = process_workflow_completion(state)
    
    # Check that analytics were injected
    assert "total_time_s" in updated_state.analytics
    assert "total_tokens" in updated_state.analytics
    
    # Check that DB row was created
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM workflows WHERE workflow_id = ?", (state.workflow_id,))
    row = cursor.fetchone()
    assert row is not None
    assert row["topic"] == "Test topic"
    assert row["status"] == "completed"
    
    conn.close()
