from fastapi import APIRouter, UploadFile, File, HTTPException
from typing import List, Dict, Any
from app.services.document_service import document_service

router = APIRouter()

@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """
    Upload a document for Hybrid RAG.
    Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX.
    """
    result = await document_service.ingest_document(file)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result

@router.get("/")
def get_documents():
    """
    Get all uploaded documents.
    """
    return document_service.get_all_documents()

@router.delete("/{document_id}")
def delete_document(document_id: str):
    """
    Delete a document and its chunks from ChromaDB.
    """
    success = document_service.delete_document(document_id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found or failed to delete.")
    return {"status": "success", "message": f"Deleted document {document_id}"}
