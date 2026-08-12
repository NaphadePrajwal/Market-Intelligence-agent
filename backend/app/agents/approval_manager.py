"""
agents/approval_manager.py
Gatekeeper for Human-in-the-Loop (HITL) review.
"""

import logging
from typing import Any
from app.models.enums import WorkflowStatus

logger = logging.getLogger(__name__)

def run(context: dict[str, Any]) -> dict[str, Any]:
    """
    Evaluates configurable rules to determine if human review is required.
    If required, sets workflow_status to WAITING_APPROVAL, which causes the
    LangGraph execution to pause.
    """
    logger.info("[approval_manager] Evaluating HITL approval rules...")
    
    verification_score = context.get("verification_score")
    hallucination_count = context.get("hallucination_count", 0)
    
    requires_approval = False
    reasons = []
    
    # Configurable rules (hardcoded for now as per requirement)
    if verification_score is not None and verification_score < 90:
        requires_approval = True
        reasons.append(f"Verification Score ({verification_score}) < 90")
        
    if hallucination_count > 0:
        requires_approval = True
        reasons.append(f"Hallucinations detected ({hallucination_count})")
        
    # If the user previously requested a revision, and it looped back,
    # we definitely want them to review it again.
    revision_requested = context.get("revision_requested", False)
    if revision_requested:
        requires_approval = True
        reasons.append("Revision was previously requested, requires re-review.")
        
    topic = context.get("user_query", "")
    if "Test HITL Workflow" in topic:
        requires_approval = True
        reasons.append("Forced pause for QA E2E Test")
        
    if requires_approval:
        logger.info(f"[approval_manager] HITL required. Reasons: {', '.join(reasons)}")
        return {
            "approval_status": "PENDING",
            "workflow_status": WorkflowStatus.WAITING_APPROVAL,
            "revision_requested": False, # Reset flag for next review cycle
            "execution_logs": [f"[ApprovalManager] Pausing workflow for HITL review. Reasons: {', '.join(reasons)}"]
        }
    else:
        logger.info("[approval_manager] Auto-approved based on rules.")
        return {
            "approval_status": "APPROVED",
            "execution_logs": ["[ApprovalManager] Auto-approved based on confidence rules. Proceeding to Editor."]
        }
