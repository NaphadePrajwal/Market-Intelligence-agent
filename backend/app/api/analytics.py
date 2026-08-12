from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException
from app.db.analytics_db import get_db_connection

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

@router.get("/overview", response_model=Dict[str, Any])
def get_overview():
    """Returns high-level statistics for the dashboard."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # Today's Workflows (SQLite: date() function and date('now'))
        cursor.execute("SELECT COUNT(*) as count FROM workflows WHERE date(timestamp) = date('now')")
        today_count = cursor.fetchone()['count']
        
        # Total Workflows
        cursor.execute("SELECT COUNT(*) as count FROM workflows")
        total_count = cursor.fetchone()['count']
        
        # Average Execution Time
        cursor.execute("SELECT AVG(execution_time_s) as avg_time FROM workflows WHERE status = 'completed'")
        avg_row = cursor.fetchone()
        avg_time = avg_row['avg_time'] if avg_row and avg_row['avg_time'] is not None else 0.0
        
        # Approval Rate
        cursor.execute("SELECT COUNT(*) as count FROM workflows WHERE approval_status = 'approved'")
        approved = cursor.fetchone()['count']
        cursor.execute("SELECT COUNT(*) as count FROM workflows WHERE approval_status != 'none' AND approval_status IS NOT NULL")
        total_reviews = cursor.fetchone()['count']
        approval_rate = (approved / total_reviews * 100) if total_reviews > 0 else 100.0
        
        # Agent stats (SQLite: NULLIF not needed, use CASE WHEN instead)
        cursor.execute('''
            SELECT agent_type, 
                   CASE WHEN SUM(execution_count) > 0 
                        THEN SUM(success_count)*1.0/SUM(execution_count) 
                        ELSE 0 END as succ_rate
            FROM agent_metrics
            GROUP BY agent_type
            ORDER BY succ_rate DESC
        ''')
        agents = cursor.fetchall()
        best_agent = agents[0]['agent_type'] if agents else "N/A"
        worst_agent = agents[-1]['agent_type'] if agents else "N/A"
        
        return {
            "today_workflows": today_count,
            "total_workflows": total_count,
            "avg_workflow_time": avg_time,
            "approval_rate": approval_rate,
            "best_agent": best_agent,
            "worst_agent": worst_agent,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@router.get("/workflows", response_model=List[Dict[str, Any]])
def get_workflow_trends():
    """Returns recent workflow data for trending charts."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT topic, execution_time_s, token_usage, reflection_score, timestamp 
            FROM workflows 
            ORDER BY timestamp DESC LIMIT 20
        ''')
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

@router.get("/agents", response_model=List[Dict[str, Any]])
def get_agent_performance():
    """Returns agent success rates and latencies."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT agent_type, 
                   SUM(execution_count) as total_executions,
                   SUM(success_count) as success_count,
                   AVG(total_duration_s/execution_count) as avg_latency
            FROM agent_metrics
            WHERE execution_count > 0
            GROUP BY agent_type
        ''')
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

@router.get("/recommendations", response_model=List[str])
def get_recommendations():
    """Returns the latest autonomous recommendations."""
    # Since recommendations are generated at the end of the workflow dynamically,
    # we can either return the static table or re-run the rule engine.
    from app.services.analytics_service import generate_recommendations
    return generate_recommendations()
