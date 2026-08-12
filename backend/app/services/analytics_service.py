import json
import logging
import os
from typing import Any, Dict, List
from app.models.workflow import WorkflowState
from app.models.task import Task
from app.db.analytics_db import get_db_connection

logger = logging.getLogger(__name__)

def process_workflow_completion(state: WorkflowState) -> WorkflowState:
    """
    Called when the workflow reaches a terminal state (COMPLETED, FAILED).
    Extracts metrics, stores them in SQLite, generates recommendations,
    and returns an updated state with attached analytics.
    """
    logger.info(f"[analytics] Processing completion for workflow {state.workflow_id}")

    # Calculate Timing and stats
    tasks: list[Task] = [Task.model_validate(t) if isinstance(t, dict) else t for t in state.tasks.values()] if state.tasks else []
    
    total_time = 0.0
    planner_time = 0.0
    research_time = 0.0
    analysis_time = 0.0
    writer_time = 0.0
    reflection_time = 0.0
    verification_time = 0.0
    approval_time = 0.0
    rag_time = 0.0
    
    total_tokens = 0
    failure_count = len(state.failed_task_ids)
    
    agent_stats: Dict[str, Dict[str, Any]] = {}
    
    for task in tasks:
        duration = task.execution_metadata.actual_duration_s or 0.0
        tokens = task.execution_metadata.actual_token_usage or 0
        total_time += duration
        total_tokens += tokens
        
        agent_type = getattr(task.agent, "value", str(task.agent))
        
        # Aggregate specific times
        if agent_type == "planner":
            planner_time += duration
        elif agent_type == "research":
            research_time += duration
        elif agent_type == "analysis":
            analysis_time += duration
        elif agent_type == "writer":
            writer_time += duration
        elif agent_type == "reflection":
            reflection_time += duration
        elif agent_type == "verification":
            verification_time += duration
        elif agent_type == "approval":
            approval_time += duration
        
        # Agent specific metrics
        if agent_type not in agent_stats:
            agent_stats[agent_type] = {
                "execution_count": 0,
                "success_count": 0,
                "failure_count": 0,
                "total_duration": 0.0,
                "token_usage": 0
            }
        
        agent_stats[agent_type]["execution_count"] += 1
        agent_stats[agent_type]["total_duration"] += duration
        agent_stats[agent_type]["token_usage"] += tokens
        if task.status.value == "completed":
            agent_stats[agent_type]["success_count"] += 1
        elif task.status.value == "failed":
            agent_stats[agent_type]["failure_count"] += 1

    # Extract global stats from state metadata if available
    llm_provider = state.metadata.get("llm_provider", "groq")
    llm_model = state.metadata.get("llm_model", os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"))
    
    # Store to SQLite
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        
        # 1. Insert Workflow (INSERT OR REPLACE for SQLite upsert)
        cursor.execute('''
            INSERT OR REPLACE INTO workflows (
                workflow_id, topic, status, execution_time_s, planner_time_s, 
                research_time_s, analysis_time_s, writer_time_s, reflection_time_s, 
                verification_time_s, approval_time_s, rag_time_s, llm_provider, 
                llm_model, token_usage, estimated_cost, reflection_score, 
                verification_score, confidence_score, approval_status, 
                revision_count, failure_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            state.workflow_id,
            state.user_query,
            state.workflow_status.value,
            total_time, planner_time, research_time, analysis_time, writer_time,
            reflection_time, verification_time, approval_time, rag_time,
            llm_provider, llm_model, total_tokens, 0.0,
            state.reflection_score, state.verification_score, state.confidence_score,
            state.metadata.get("approval_status", "none"),
            state.writer_revisions, failure_count
        ))
        
        # 2. Insert Agent Metrics
        for agent_name, stats in agent_stats.items():
            cursor.execute('''
                INSERT INTO agent_metrics (
                    workflow_id, agent_type, execution_count, success_count, 
                    failure_count, total_duration_s, token_usage
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                state.workflow_id, agent_name, stats["execution_count"], 
                stats["success_count"], stats["failure_count"], 
                stats["total_duration"], stats["token_usage"]
            ))
            
        conn.commit()
        
        # 7. Update Execution History if this came from the scheduler
        if getattr(state, "execution_source", None) in ["scheduled", "manual", "api"]:
            cursor.execute('''
                UPDATE execution_history 
                SET end_time = CURRENT_TIMESTAMP, status = ?, duration_s = ?, error_details = ?
                WHERE workflow_id = ?
            ''', (state.workflow_status.value, total_time, json.dumps(state.errors) if state.errors else None, state.workflow_id))
            conn.commit()
            
    except Exception as e:
        logger.error(f"Error persisting analytics: {e}")
        conn.rollback()
    finally:
        conn.close()

    # Generate Recommendations
    recommendations = generate_recommendations()
    
    # Generate Learning Summary
    learning_summary = f"Workflow completed in {total_time:.2f}s using {total_tokens} tokens. Generated {len(recommendations)} recommendations."

    # Return updated state
    return state.model_copy(update={
        "analytics": {
            "total_time_s": total_time,
            "total_tokens": total_tokens,
            "failure_count": failure_count
        },
        "performance_metrics": agent_stats,
        "recommendations": recommendations,
        "learning_summary": learning_summary
    })


def generate_recommendations() -> List[str]:
    """
    Analyzes historical data in PostgreSQL to formulate recommendations.
    Currently uses rule-based heuristics based on recent workflows.
    """
    conn = get_db_connection()
    recommendations = []
    
    try:
        cursor = conn.cursor()
        
        # Analyze last 10 workflows (SQLite: subquery alias not needed the same way)
        cursor.execute('''
            SELECT AVG(revision_count) as avg_rev
            FROM (SELECT revision_count FROM workflows ORDER BY timestamp DESC LIMIT 10)
        ''')
        row = cursor.fetchone()
        if row and row['avg_rev'] is not None:
            avg_reflections = row['avg_rev']
            if avg_reflections > 2.0:
                recommendations.append("Reflection cycles are increasing (>2.0 avg). Consider prompt tuning for the Writer agent to improve first-draft quality.")
                
        # Analyze agent failure rates (SQLite: use CASE WHEN instead of NULLIF)
        cursor.execute('''
            SELECT agent_type, 
                   CASE WHEN SUM(execution_count) > 0 
                        THEN SUM(failure_count)*1.0/SUM(execution_count)
                        ELSE 0 END as fail_rate
            FROM agent_metrics
            WHERE execution_count > 0
            GROUP BY agent_type
            HAVING CASE WHEN SUM(execution_count) > 0 
                        THEN SUM(failure_count)*1.0/SUM(execution_count)
                        ELSE 0 END > 0.2
        ''')
        for agent_row in cursor.fetchall():
            recommendations.append(f"Agent '{agent_row['agent_type']}' is experiencing high failure rates (>20%). Review execution logs for potential bottlenecks or API issues.")
            
        # Store these recommendations in DB for the most recent workflow (this run)
        # We will retrieve workflow_id later if needed, but for now we just return them.
        
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}")
    finally:
        conn.close()
        
    return recommendations
