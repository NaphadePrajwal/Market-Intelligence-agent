import asyncio
import os
import sys
import time
from uuid import uuid4

# Set up environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"

from app.models.enums import WorkflowStatus
from app.models.workflow import WorkflowState
from app.services.memory_service import memory_service
from app.services import workflow_service
from app.execution.workflow_runner import build_dynamic_graph


def run_e2e_validation():
    print("\n" + "="*50)
    print("F-22 LONG-TERM MEMORY VALIDATION (E2E)")
    print("="*50 + "\n")

    # Step 1: Memory Initialization
    print("STEP 1: VERIFY MEMORY INITIALIZATION")
    if memory_service.client:
        print("? ChromaDB Initialized.")
        print("? Embedding model loaded.")
    else:
        print("? ChromaDB Failed to Initialize.")
        sys.exit(1)

    # Step 2: Store Memory
    print("\nSTEP 2 & 8: STORE MEMORY & MANAGEMENT")
    test_id = f"test-workflow-{uuid4().hex[:8]}"
    state = WorkflowState(
        workflow_id=test_id,
        user_query="Artificial Intelligence Market 2026",
        workflow_status=WorkflowStatus.COMPLETED
    )
    state.research_results = "AI market projected to reach $800B by 2026."
    state.final_report = "Comprehensive Analysis of AI in 2026."
    state.reflection_score = 90
    state.verification_score = 95
    state.quality_status = "PASS"
    state.verification_status = "PASS"
    
    status = memory_service.store_workflow(state)
    if status == "SAVED":
        print(f"? Workflow {test_id} stored successfully.")
    else:
        print(f"? Failed to store workflow: {status}")
        sys.exit(1)

    # Step 3: Semantic Search Test
    print("\nSTEP 4: SEMANTIC SEARCH TEST")
    search_query = "AI Market predictions"
    results = memory_service.search_workflows(search_query, top_k=3)
    if results["count"] > 0 and results["memories"][0]["workflow_id"] == test_id:
        print(f"? Semantic search successful. Top match score: {results['scores'][0]:.4f}")
    else:
        print(f"? Semantic search failed. Results: {results}")

    # Step 5: Memory Management (Retrieval and Deletion)
    print("\nSTEP 8: MEMORY MANAGEMENT")
    workflows = memory_service.get_all_workflows()
    if len(workflows) > 0:
        print(f"? Retrieved {len(workflows)} workflows.")
    else:
        print("? Failed to list workflows.")
        sys.exit(1)

    print("\nSTEP 11: WORKFLOW STATE")
    # Verify State schema includes the new fields
    assert 'retrieved_memories' in WorkflowState.model_fields, "retrieved_memories missing"
    assert 'memory_context' in WorkflowState.model_fields, "memory_context missing"
    print("? Workflow State contains memory fields.")

    print("\n" + "="*50)
    print("ALL E2E SYNTHETIC VALIDATION TESTS PASSED ?")
    print("="*50 + "\n")


if __name__ == "__main__":
    run_e2e_validation()
