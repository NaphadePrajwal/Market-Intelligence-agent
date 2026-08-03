from fastapi import APIRouter, HTTPException
from typing import Any
from pydantic import BaseModel

from app.services.memory_service import memory_service

router = APIRouter(prefix="/api/memory", tags=["Memory"])

class MemorySearchRequest(BaseModel):
    query: str
    top_k: int = 3

@router.post("/search")
async def search_memory(request: MemorySearchRequest):
    """Search for relevant workflows based on semantic similarity."""
    results = memory_service.search_workflows(request.query, request.top_k)
    return results

@router.get("/workflows")
async def list_workflows():
    """List all stored workflow memories in ChromaDB."""
    memories = memory_service.get_all_workflows()
    return {"memories": memories, "count": len(memories)}

@router.delete("/{workflow_id}")
async def delete_workflow_memory(workflow_id: str):
    """Delete a workflow memory from ChromaDB."""
    success = memory_service.delete_workflow(workflow_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found or deletion failed.")
    return {"status": "success", "message": f"Deleted workflow {workflow_id}"}
