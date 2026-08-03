"""
services/memory_service.py
Persistent semantic memory storage via ChromaDB.
"""
import os
import uuid
import logging
from typing import Any, Optional
from datetime import datetime
from pathlib import Path

# Fix for chroma + sqlite3 depending on OS (sometimes needs pysqlite3)
try:
    __import__("pysqlite3")
    import sys
    sys.modules["sqlite3"] = sys.modules.pop("pysqlite3")
except ImportError:
    pass

import chromadb
from chromadb.config import Settings
from langchain_community.embeddings import HuggingFaceEmbeddings

from app.models.workflow import WorkflowState

logger = logging.getLogger(__name__)

# Constants
CHROMA_DB_DIR = Path(__file__).resolve().parents[2] / "chroma_db"
COLLECTION_NAME = "market_research_workflows"
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


class MemoryService:
    def __init__(self):
        """Initialise ChromaDB client and embedding model."""
        os.makedirs(CHROMA_DB_DIR, exist_ok=True)
        try:
            self.client = chromadb.PersistentClient(
                path=str(CHROMA_DB_DIR),
                settings=Settings(anonymized_telemetry=False)
            )
            # Embedding function
            self.embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
            
            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"description": "InsightForge Workflow Memories"}
            )
            logger.info(f"MemoryService initialized with DB at {CHROMA_DB_DIR}")
        except Exception as e:
            logger.error(f"Failed to initialize MemoryService: {e}")
            self.client = None

    def store_workflow(self, state: WorkflowState) -> str:
        """
        Store a completed workflow as a semantic memory.
        The embedding text is primarily based on the user query and research topic.
        """
        if not self.client:
            logger.error("MemoryService not available.")
            return "FAILED"

        # Prevent duplicate workflows
        existing = self.collection.get(ids=[state.workflow_id])
        if existing and existing["ids"]:
            logger.info(f"Workflow {state.workflow_id} already exists in memory.")
            return "SAVED"

        # Combine text for vector embedding (Semantic representation of the memory)
        content_for_embedding = f"Query: {state.user_query}\nGoal: {state.research_goal}\n"
        if state.planner_output and "topic" in state.planner_output:
            content_for_embedding += f"Topic: {state.planner_output['topic']}\n"
        
        # We also store a heavy payload of metadata to reconstruct the memory later
        metadata = {
            "workflow_id": state.workflow_id,
            "user_query": state.user_query,
            "research_goal": state.research_goal,
            "timestamp": datetime.now().isoformat(),
            # We truncate large texts to fit within typical metadata limits for vector DBs
            "research_summary": state.research_results[:2000] if state.research_results else "",
            "final_report": state.final_report[:2000] if state.final_report else "",
            "verification_score": state.verification_score or 0,
            "trust_score": state.trust_score or 0,
            "source_quality_score": state.source_quality_score or 0,
        }

        try:
            embedding_vector = self.embeddings.embed_query(content_for_embedding)
            
            self.collection.add(
                ids=[state.workflow_id],
                embeddings=[embedding_vector],
                metadatas=[metadata],
                documents=[content_for_embedding]
            )
            logger.info(f"Stored workflow {state.workflow_id} to Memory DB.")
            return "SAVED"
        except Exception as e:
            logger.error(f"Failed to store workflow {state.workflow_id} to Memory DB: {e}")
            return "FAILED"

    def search_workflows(self, query: str, top_k: int = 3) -> dict[str, Any]:
        """
        Retrieve semantically relevant workflows for a given query.
        """
        if not self.client:
            return {"memories": [], "scores": [], "count": 0}

        try:
            query_embedding = self.embeddings.embed_query(query)
            
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            
            memories = []
            scores = []
            
            if results and "metadatas" in results and results["metadatas"]:
                for i, meta in enumerate(results["metadatas"][0]):
                    memories.append(meta)
                    # Chroma returns distance (lower is better). We can invert for similarity.
                    dist = results["distances"][0][i] if "distances" in results else 0
                    scores.append(round(1.0 / (1.0 + dist), 4))
                    
            logger.info(f"Retrieved {len(memories)} memories for query.")
            return {
                "memories": memories,
                "scores": scores,
                "count": len(memories)
            }
        except Exception as e:
            logger.error(f"Failed to search Memory DB: {e}")
            return {"memories": [], "scores": [], "count": 0}

    def get_all_workflows(self) -> list[dict[str, Any]]:
        """List all stored workflow memories."""
        if not self.client:
            return []
        try:
            results = self.collection.get()
            return results.get("metadatas", [])
        except Exception as e:
            logger.error(f"Failed to list memories: {e}")
            return []
            
    def delete_workflow(self, workflow_id: str) -> bool:
        """Delete a workflow memory."""
        if not self.client:
            return False
        try:
            self.collection.delete(ids=[workflow_id])
            logger.info(f"Deleted workflow {workflow_id} from Memory DB.")
            return True
        except Exception as e:
            logger.error(f"Failed to delete workflow {workflow_id}: {e}")
            return False

# Singleton instance for the service layer
memory_service = MemoryService()
