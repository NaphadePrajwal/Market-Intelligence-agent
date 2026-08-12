import pytest
import os
from unittest.mock import MagicMock, patch
from datetime import datetime

from app.models.workflow import WorkflowState
from app.export.export_service import _process_export

@pytest.fixture
def mock_state():
    import uuid
    from app.models.enums import WorkflowStatus
    
    state = WorkflowState(
        workflow_id=str(uuid.uuid4()),
        status=WorkflowStatus.COMPLETED,
        research_results="# Test Report\n\n## Subheading\n\nThis is a test paragraph.",
        created_at=datetime.now(),
        metadata={"topic": "Test Topic"},
        performance_metrics={"total_duration_s": 42.5},
        analytics={"avg_reflection_score": 0.9}
    )
    return state

@pytest.fixture
def export_id():
    import uuid
    return str(uuid.uuid4())

@patch('app.export.export_service.get_export_db_connection')
def test_export_all_formats(mock_db, mock_state, export_id, tmp_path):
    # Mock DB connection
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value = mock_cursor
    mock_db.return_value = mock_conn
    
    # We will override the output directory in _process_export
    # Because it uses REPORTS_DIR, let's patch REPORTS_DIR
    with patch('app.main.REPORTS_DIR', tmp_path):
        os.makedirs(os.path.join(str(tmp_path), "exports"), exist_ok=True)
        
        formats = ['pdf', 'docx', 'pptx', 'html', 'markdown', 'csv', 'excel']
        for fmt in formats:
            _process_export(export_id, mock_state.workflow_id, fmt, mock_state, {})
            
            # Check if file was created
            # The db update call gives us the path
            args, kwargs = mock_cursor.execute.call_args
            query = args[0]
            params = args[1]
            
            # The params for successful update are (file_path, file_size, export_id)
            assert "completed" in query
            file_path = params[0]
            assert os.path.exists(file_path), f"File {file_path} for format {fmt} was not created!"
            assert os.path.getsize(file_path) > 0
