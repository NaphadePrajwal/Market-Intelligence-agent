"""
agents/verification.py
Autonomous Factual Verification Agent.

Design rationale:
    The verification agent intercepts the draft after Reflection and before Editor.
    It evaluates factual accuracy, detects hallucinations, and assigns credibility.
    If it scores >= 90 (PASS), it completes and the downstream editor runs.
    If it scores < 90 (FAIL), it triggers a rewrite by spawning a NEW writer task,
    a NEW reflection task, and a NEW verification task dynamically.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from typing import Any
import uuid

from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from app.graph.state import GraphState
from app.models.enums import AgentType, Priority, TaskStatus
from app.llm.router import router
from app.models.task import ExecutionMetadata, Task


class VerificationOutput(BaseModel):
    verification_score: int = Field(description="Score out of 100 based on factual accuracy.")
    confidence: int = Field(description="Confidence score in the facts presented (0-100).")
    trust_score: int = Field(description="Overall trust score encompassing verification and confidence (0-100).")
    source_quality_score: int = Field(description="Aggregate credibility score of the sources used (0-100).")
    decision: str = Field(description="Either 'PASS' (>= 90) or 'REWRITE' (< 90).")
    verified_claims: int = Field(description="Number of claims successfully verified against sources.")
    failed_claims: int = Field(description="Number of unsupported, conflicting, or false claims.")
    hallucinations: int = Field(description="Number of detected hallucinations (fake facts, broken URLs).")
    issues: list[str] = Field(description="List of very short sentences detailing specific factual errors.", max_length=5)
    recommendations: list[str] = Field(description="List of very short actionable recommendations to fix the errors.", max_length=5)


VERIFICATION_PROMPT = """You are a Professional Fact Checker and Investigative Research Analyst.
Your job is to rigorously verify the factual accuracy of a drafted market intelligence report, using the provided raw research results as your source of truth.

Your responsibilities:
1. Verify factual claims, numerical statistics, dates, and names.
2. Detect hallucinations (unsupported facts, invented statistics, fake citations).
3. Evaluate source reliability to generate a source_quality_score (0-100).
4. Calculate an overall trust_score (0-100) combining verification and confidence scores.

Compare the Draft Report against the Raw Research Results.
If the draft contains unsupported claims, fake numbers, or hallucinates data not found in the raw research, you must FAIL the report (Score < 90).
If it is completely accurate based on the raw research, output "decision": "PASS".

For "issues" and "recommendations", keep each item under 10 words to prevent generation timeouts. Be extremely concise.
"""

def run(state: Any) -> dict[str, Any]:
    """
    Execute the Verification Agent.
    """
    topic = state.get("user_query", "")
    report_draft = state.get("report_draft", "")
    research_results = state.get("research_results", "")
    cycles = state.get("verification_cycles", 0)
    current_task_id = state.get("current_task_id", "")
    all_tasks = state.get("all_tasks", {})
    
    start = datetime.now()
    llm = router.get_model("verification")
    structured_llm = llm.with_structured_output(VerificationOutput)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", VERIFICATION_PROMPT),
        ("human", "Topic: {topic}\n\nRaw Research Results (Source of Truth):\n{research_results}\n\nDraft Report:\n{report_draft}\n\nVerify the report.")
    ])
    
    chain = prompt | structured_llm
    
    try:
        result: VerificationOutput = chain.invoke({
            "topic": topic,
            "research_results": research_results,
            "report_draft": report_draft,
        })
        
        elapsed = int((datetime.now() - start).total_seconds())
        
        score = result.verification_score
        decision = result.decision
        
        history_entry = {
            "cycle": cycles + 1,
            "score": score,
            "confidence": result.confidence,
            "trust_score": result.trust_score,
            "source_quality_score": result.source_quality_score,
            "decision": decision,
            "issues": result.issues,
            "verified_claims": result.verified_claims,
            "failed_claims": result.failed_claims,
            "hallucinations": result.hallucinations,
            "evaluated_at": datetime.now().isoformat()
        }
        
        log_msg = f"[{datetime.now().isoformat()}] [verification] Evaluated in {elapsed}s. Score: {score}. Decision: {decision}."
        
        if score >= 90 or cycles >= 1: # Max 2 cycles (0, 1)
            return {
                "verification_score": score,
                "verification_status": "PASS" if score >= 90 else "PASS (MAX CYCLES)",
                "verification_cycles": cycles + 1,
                "confidence_score": result.confidence,
                "trust_score": result.trust_score,
                "source_quality_score": result.source_quality_score,
                "verified_claims": result.verified_claims,
                "failed_claims": result.failed_claims,
                "hallucination_count": result.hallucinations,
                "verification_history": [history_entry],
                "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [verification] Draft verified."],
                "task_status": {**state.get("task_status", {}), "verification": "completed"},
                "llm_routing_metadata": [router.get_active_config("verification")],
            }
        
        # FAIL - trigger rewrite (Writer -> Reflection -> Verification)
        uid = uuid.uuid4().hex[:6]
        writer_id = f"writer_rev_ver_{cycles + 1}_{uid}"
        reflection_id = f"reflection_rev_ver_{cycles + 1}_{uid}"
        verification_id = f"verification_rev_ver_{cycles + 1}_{uid}"
        
        new_tasks = {}
        
        new_tasks[writer_id] = Task(
            id=writer_id,
            title=f"Executive Writer (Fact Correction {cycles + 1})",
            description="Revise the report draft based on rigorous factual verification feedback.",
            agent=AgentType.WRITER,
            priority=Priority.HIGH,
            depends_on=[], # Instantly ready!
            execution_metadata=ExecutionMetadata(estimated_duration_s=60.0),
            tags=["revision", "writer", "fact-correction"],
            metadata={"workflow_position": "revision_writer"}
        ).model_dump()
        
        new_tasks[reflection_id] = Task(
            id=reflection_id,
            title=f"Autonomous Quality Reflection (Fact Correction {cycles + 1})",
            description="Evaluate the revised report draft for quality after fact correction.",
            agent=AgentType.REFLECTION,
            priority=Priority.HIGH,
            depends_on=[writer_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=30.0),
            tags=["quality", "reflection", "revision"],
            metadata={"workflow_position": "quality_gate"}
        ).model_dump()
        
        new_tasks[verification_id] = Task(
            id=verification_id,
            title=f"Autonomous Factual Verification (Revision {cycles + 1})",
            description="Re-verify the factual accuracy of the revised report.",
            agent=AgentType.VERIFICATION,
            priority=Priority.HIGH,
            depends_on=[reflection_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=45.0),
            tags=["quality", "verification", "revision"],
            metadata={"workflow_position": "verification_gate"}
        ).model_dump()
        
        # Update downstream tasks to depend on the new Verification task
        for tid, t_raw in all_tasks.items():
            status_val = getattr(t_raw.get("status"), "value", t_raw.get("status"))
            if status_val in ["planned", "ready", "PLANNED", "READY"]:
                deps = t_raw.get("depends_on", [])
                if current_task_id in deps:
                    updated_task = Task(**t_raw)
                    updated_task.depends_on = [dep if dep != current_task_id else verification_id for dep in deps]
                    new_tasks[tid] = updated_task.model_dump()
        
        feedback_list = result.issues + result.recommendations
        
        return {
            "verification_score": score,
            "verification_status": "REWRITE",
            "verification_cycles": cycles + 1,
            "writer_revisions": state.get("writer_revisions", 0) + 1,
            "confidence_score": result.confidence,
            "trust_score": result.trust_score,
            "source_quality_score": result.source_quality_score,
            "verified_claims": result.verified_claims,
            "failed_claims": result.failed_claims,
            "hallucination_count": result.hallucinations,
            "verification_feedback": feedback_list, # appending
            "verification_history": [history_entry],
            "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [verification] Spawning fact-correction tasks."],
            "tasks": new_tasks,
            "task_status": {**state.get("task_status", {}), "verification": "completed"},
            "llm_routing_metadata": [router.get_active_config("verification")],
        }
        
    except Exception as exc:
        # Fallback to REWRITE on LLM parse errors to avoid fatal pipeline crashes
        score = 50
        decision = "REWRITE"
        issues = ["Automated fallback due to Verification LLM error."]
        
        history_entry = {
            "cycle": cycles + 1,
            "score": score,
            "confidence": 0,
            "trust_score": 0,
            "source_quality_score": 0,
            "decision": decision,
            "issues": issues,
            "verified_claims": 0,
            "failed_claims": 1,
            "hallucinations": 0,
            "evaluated_at": datetime.now().isoformat()
        }
        
        log_msg = f"[{datetime.now().isoformat()}] [verification] LLM parsing failed. Falling back to REWRITE."
        
        uid = uuid.uuid4().hex[:6]
        writer_id = f"writer_rev_ver_{cycles + 1}_{uid}"
        reflection_id = f"reflection_rev_ver_{cycles + 1}_{uid}"
        verification_id = f"verification_rev_ver_{cycles + 1}_{uid}"
        
        new_tasks = {}
        
        new_tasks[writer_id] = Task(
            id=writer_id,
            title=f"Executive Writer (Fact Correction {cycles + 1})",
            description="Revise the report draft based on rigorous factual verification feedback.",
            agent=AgentType.WRITER,
            priority=Priority.HIGH,
            depends_on=[],
            execution_metadata=ExecutionMetadata(estimated_duration_s=60.0),
            tags=["revision", "writer", "fact-correction"],
            metadata={"workflow_position": "revision_writer"}
        ).model_dump()
        
        new_tasks[reflection_id] = Task(
            id=reflection_id,
            title=f"Autonomous Quality Reflection (Fact Correction {cycles + 1})",
            description="Evaluate the revised report draft for quality.",
            agent=AgentType.REFLECTION,
            priority=Priority.HIGH,
            depends_on=[writer_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=30.0),
            tags=["quality", "reflection", "revision"],
            metadata={"workflow_position": "quality_gate"}
        ).model_dump()
        
        new_tasks[verification_id] = Task(
            id=verification_id,
            title=f"Autonomous Factual Verification (Revision {cycles + 1})",
            description="Re-verify the factual accuracy of the revised report.",
            agent=AgentType.VERIFICATION,
            priority=Priority.HIGH,
            depends_on=[reflection_id],
            execution_metadata=ExecutionMetadata(estimated_duration_s=45.0),
            tags=["quality", "verification", "revision"],
            metadata={"workflow_position": "verification_gate"}
        ).model_dump()
        
        for tid, t_raw in all_tasks.items():
            status_val = getattr(t_raw.get("status"), "value", t_raw.get("status"))
            if status_val in ["planned", "ready", "PLANNED", "READY"]:
                deps = t_raw.get("depends_on", [])
                if current_task_id in deps:
                    updated_task = Task(**t_raw)
                    updated_task.depends_on = [dep if dep != current_task_id else verification_id for dep in deps]
                    new_tasks[tid] = updated_task.model_dump()
                    
        return {
            "verification_score": score,
            "verification_status": "REWRITE",
            "verification_cycles": cycles + 1,
            "writer_revisions": state.get("writer_revisions", 0) + 1,
            "confidence_score": 0,
            "trust_score": 0,
            "source_quality_score": 0,
            "verified_claims": 0,
            "failed_claims": 1,
            "hallucination_count": 0,
            "verification_feedback": issues,
            "verification_history": [history_entry],
            "execution_logs": [log_msg, f"[{datetime.now().isoformat()}] [verification] Error: {str(exc)[:200]}"],
            "tasks": new_tasks,
            "task_status": {**state.get("task_status", {}), "verification": "completed"}
        }
