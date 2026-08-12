import time
from typing import Dict, Any
from app.models.workflow import WorkflowState
from app.services.memory_service import memory_service
from app.services.document_service import document_service
from app.tools.search_tools import _ddg_search
import logging

logger = logging.getLogger(__name__)

def hybrid_retrieval_node(state: WorkflowState) -> Dict[str, Any]:
    """
    Executes the Hybrid RAG pipeline before the Planner runs.
    Retrieves and merges:
    1. Uploaded Document Chunks (ChromaDB)
    2. Workflow Memories (ChromaDB)
    3. Live Web Research (DuckDuckGo)
    """
    logger.info(f"[hybrid_retrieval_node] Executing for workflow {state.workflow_id}")
    
    if state.tasks:
        logger.info(f"[hybrid_retrieval_node] Bypassing as tasks already exist (resuming).")
        return {}
    
    query = state.user_query
    start_time = time.time()
    
    # 1. Retrieve Uploaded Documents
    doc_results = document_service.search_documents(query, top_k=5)
    
    # 2. Retrieve Workflow Memory
    mem_results = memory_service.search_workflows(query, top_k=3)
    
    # 3. Perform Initial Web Research
    web_results = ""
    try:
        web_results = _ddg_search.run(query)
    except Exception as e:
        logger.warning(f"Initial web search failed: {e}")
        web_results = "Web search unavailable."
        
    # Construct unified context block
    hybrid_context_parts = []
    
    hybrid_context_parts.append("================ UPLOADED DOCUMENTS ================")
    if doc_results["count"] > 0:
        for chunk in doc_results["chunks"]:
            filename = chunk.get("filename", "Unknown")
            score = chunk.get("score", 0.0)
            text = chunk.get("text", "")
            hybrid_context_parts.append(f"[Source: Document '{filename}' | Relevance: {score}]\n{text}\n")
    else:
        hybrid_context_parts.append("No uploaded documents provided or matched.\n")
        
    hybrid_context_parts.append("================ WORKFLOW MEMORY ================")
    if mem_results["count"] > 0:
        for mem in mem_results["memories"]:
            w_id = mem.get("workflow_id", "Unknown")
            score = mem.get("score", 0.0)
            summary = mem.get("research_summary", "")
            hybrid_context_parts.append(f"[Source: Past Workflow '{w_id}' | Relevance: {score}]\n{summary}\n")
    else:
        hybrid_context_parts.append("No historical workflows matched.\n")
        
    hybrid_context_parts.append("================ INITIAL WEB RESEARCH ================")
    hybrid_context_parts.append(web_results)
    
    merged_context = "\n".join(hybrid_context_parts)
    
    retrieval_time = round(time.time() - start_time, 2)
    logger.info(f"[hybrid_retrieval_node] Completed in {retrieval_time}s")
    
    return {
        "retrieved_chunks": doc_results["chunks"],
        "retrieval_scores": doc_results["scores"],
        "retrieval_metadata": [{"type": "hybrid", "time": retrieval_time}],
        "hybrid_context": merged_context
    }
