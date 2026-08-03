from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from app.services.document_service import document_service
from app.services.memory_service import memory_service
from app.tools.search_tools import _ddg_search

router = APIRouter()

@router.post("/query")
def test_hybrid_query(query: str):
    """
    Test the hybrid RAG query mechanism without running a full LangGraph workflow.
    """
    doc_results = document_service.search_documents(query, top_k=3)
    mem_results = memory_service.search_workflows(query, top_k=3)
    
    # Simple web search
    try:
        web_results = _ddg_search.run(query)
    except Exception as e:
        web_results = f"Web Search Failed: {e}"

    return {
        "query": query,
        "documents": doc_results,
        "memory": mem_results,
        "web": web_results
    }
