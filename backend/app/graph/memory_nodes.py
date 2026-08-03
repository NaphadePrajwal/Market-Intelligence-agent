"""
graph/memory_nodes.py
LangGraph nodes for retrieving and storing long-term semantic memory.
"""
import logging
from typing import Any

from app.models.workflow import WorkflowState
from app.models.enums import WorkflowStatus
from app.services.memory_service import memory_service

logger = logging.getLogger(__name__)


def memory_retrieval_node(state: WorkflowState) -> dict[str, Any]:
    """
    LangGraph node executed before the Planner.
    Retrieves semantic memory from ChromaDB based on the user query.
    """
    logger.info(f"[memory_retrieval] Searching memory for query: '{state.user_query}'")
    
    # Retrieve memories
    results = memory_service.search_workflows(query=state.user_query, top_k=3)
    
    # Format context for the planner and researchers
    memory_context_str = ""
    if results["count"] > 0:
        memory_context_str = "The following related historical research is available:\n\n"
        for i, memory in enumerate(results["memories"]):
            score = results["scores"][i]
            memory_context_str += f"--- Memory {i+1} (Relevance: {score}) ---\n"
            memory_context_str += f"Query: {memory.get('user_query', '')}\n"
            memory_context_str += f"Key Findings: {memory.get('research_summary', '')}\n"
            memory_context_str += "\n"
    else:
        memory_context_str = "No highly relevant historical research found in long-term memory."
        
    logger.info(f"[memory_retrieval] Found {results['count']} relevant memories.")
    
    return {
        "retrieved_memories": results["memories"],
        "memory_similarity_scores": results["scores"],
        "memory_count": results["count"],
        "memory_context": memory_context_str
    }


def memory_storage_node(state: WorkflowState) -> dict[str, Any]:
    """
    LangGraph node executed after Editor (or at workflow completion).
    Stores the completed workflow context to ChromaDB.
    """
    logger.info(f"[memory_storage] Archiving workflow {state.workflow_id} to long-term memory.")
    
    # We only store successfully completed or partially successful workflows
    if state.failed_node and not state.final_report:
        logger.info("[memory_storage] Workflow failed early, skipping memory storage.")
        return {"memory_storage_status": "SKIPPED"}
        
    status = memory_service.store_workflow(state)
    
    return {
        "memory_storage_status": status
    }
