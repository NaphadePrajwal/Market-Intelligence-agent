import os
import uuid
import tempfile
import pandas as pd
from typing import List, Dict, Any
from fastapi import UploadFile
from pathlib import Path

# Parsers
import fitz  # PyMuPDF
from docx import Document as DocxDocument

# Vector DB
import chromadb
from chromadb.config import Settings
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain.text_splitter import RecursiveCharacterTextSplitter

import logging

logger = logging.getLogger(__name__)

# Same embedding model as MemoryService to ensure consistency
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
COLLECTION_NAME = "insightforge_documents"
CHROMA_DB_DIR = Path(__file__).parent.parent.parent / "chroma_db"


class DocumentService:
    def __init__(self):
        self.client = None
        self.collection = None
        self.embeddings = None
        
        try:
            self.client = chromadb.PersistentClient(
                path=str(CHROMA_DB_DIR),
                settings=Settings(anonymized_telemetry=False)
            )
            self.embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
            
            self.collection = self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"description": "InsightForge Uploaded Documents"}
            )
            logger.info(f"DocumentService initialized with DB at {CHROMA_DB_DIR}")
        except Exception as e:
            logger.error(f"Failed to initialize DocumentService: {e}")

    async def ingest_document(self, file: UploadFile) -> Dict[str, Any]:
        """
        Parses an uploaded file, extracts text, chunks it, and stores it in ChromaDB.
        """
        if not self.client:
            return {"error": "DocumentService ChromaDB client not initialized."}

        filename = file.filename
        doc_id = str(uuid.uuid4())
        ext = os.path.splitext(filename)[1].lower()
        
        # 1. Read bytes
        content = await file.read()
        
        # 2. Extract Text
        full_text = ""
        try:
            if ext == ".pdf":
                full_text = self._parse_pdf(content)
            elif ext == ".docx":
                full_text = self._parse_docx(content)
            elif ext in [".txt", ".md"]:
                full_text = content.decode("utf-8")
            elif ext == ".csv":
                full_text = self._parse_csv(content)
            elif ext == ".xlsx":
                full_text = self._parse_excel(content)
            else:
                return {"error": f"Unsupported file extension: {ext}"}
        except Exception as e:
            logger.error(f"Error parsing document {filename}: {e}")
            return {"error": f"Failed to parse document: {str(e)}"}
            
        if not full_text.strip():
            return {"error": "No text extracted from document."}
            
        # 3. Chunking
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            separators=["\n\n", "\n", ".", " ", ""]
        )
        chunks = text_splitter.split_text(full_text)
        
        # 4. Generate Embeddings & Store
        try:
            ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
            metadatas = [
                {
                    "document_id": doc_id,
                    "filename": filename,
                    "chunk_index": i,
                    "file_type": ext
                }
                for i in range(len(chunks))
            ]
            
            embeddings = self.embeddings.embed_documents(chunks)
            
            self.collection.add(
                ids=ids,
                documents=chunks,
                embeddings=embeddings,
                metadatas=metadatas
            )
            
            logger.info(f"Ingested document {filename}: {len(chunks)} chunks.")
            
            return {
                "document_id": doc_id,
                "filename": filename,
                "chunks": len(chunks),
                "status": "success"
            }
        except Exception as e:
            logger.error(f"Failed to embed and store document {filename}: {e}")
            return {"error": f"Storage failed: {str(e)}"}

    def get_all_documents(self) -> List[Dict[str, Any]]:
        if not self.collection:
            return []
            
        # To get unique documents, we can fetch all metadata and deduplicate by document_id
        # Note: In production with millions of chunks, we'd use a relational DB for document tracking.
        results = self.collection.get(include=["metadatas"])
        docs = {}
        if results and results["metadatas"]:
            for meta in results["metadatas"]:
                doc_id = meta.get("document_id")
                if doc_id and doc_id not in docs:
                    docs[doc_id] = {
                        "document_id": doc_id,
                        "filename": meta.get("filename"),
                        "file_type": meta.get("file_type")
                    }
        return list(docs.values())

    def delete_document(self, document_id: str) -> bool:
        if not self.collection:
            return False
            
        try:
            # Delete all chunks for this document_id
            self.collection.delete(where={"document_id": document_id})
            return True
        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {e}")
            return False

    def search_documents(self, query: str, top_k: int = 5) -> Dict[str, Any]:
        """
        Search for top_k document chunks relevant to query.
        """
        if not self.collection:
            return {"count": 0, "chunks": [], "scores": []}
            
        try:
            query_embedding = self.embeddings.embed_query(query)
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )
            
            if not results["ids"] or len(results["ids"][0]) == 0:
                return {"count": 0, "chunks": [], "scores": []}
                
            chunks = []
            distances = results["distances"][0]
            for i, chunk_text in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i]
                
                # Convert L2 distance to a basic similarity score (0-1 approx)
                score = 1.0 / (1.0 + distances[i])
                
                chunks.append({
                    "id": results["ids"][0][i],
                    "text": chunk_text,
                    "filename": meta.get("filename"),
                    "document_id": meta.get("document_id"),
                    "score": round(score, 4)
                })
                
            return {
                "count": len(chunks),
                "chunks": chunks,
                "scores": [c["score"] for c in chunks]
            }
        except Exception as e:
            logger.error(f"Error searching documents: {e}")
            return {"count": 0, "chunks": [], "scores": []}

    # -- Parsers --
    def _parse_pdf(self, content: bytes) -> str:
        text = []
        with fitz.open(stream=content, filetype="pdf") as doc:
            for page in doc:
                text.append(page.get_text())
        return "\n\n".join(text)

    def _parse_docx(self, content: bytes) -> str:
        import io
        doc = DocxDocument(io.BytesIO(content))
        text = [para.text for para in doc.paragraphs if para.text]
        return "\n\n".join(text)

    def _parse_csv(self, content: bytes) -> str:
        import io
        df = pd.read_csv(io.BytesIO(content))
        return df.to_string()

    def _parse_excel(self, content: bytes) -> str:
        import io
        df = pd.read_excel(io.BytesIO(content))
        return df.to_string()

document_service = DocumentService()
