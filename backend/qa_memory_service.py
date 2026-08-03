import os
import shutil
import time
from uuid import uuid4

from app.models.enums import WorkflowStatus
from app.models.workflow import WorkflowState
from app.services.memory_service import memory_service


def test_memory_service():
    print("Testing Memory Service...")
    
    # Clean up previous test DB if any (just in case it's lingering)
    # But wait, MemoryService uses 'chroma_db'. 
    # Let's not delete the actual DB but rather insert a unique test item.
    
    test_workflow_id = f"test-memory-{uuid4().hex[:8]}"
    test_query = "What is the impact of quantum computing on modern cryptography?"
    
    state = WorkflowState(
        workflow_id=test_workflow_id,
        user_query=test_query,
        workflow_status=WorkflowStatus.COMPLETED
    )
    
    # Fill with some dummy data
    state.research_results = "Quantum computing threatens RSA and ECC algorithms. Shor's algorithm can break them efficiently. Post-quantum cryptography (PQC) is being developed."
    state.final_report = "Quantum Computing and Cryptography Report: ... (details)"
    
    # 1. Store the workflow
    print(f"1. Storing workflow {test_workflow_id}...")
    status = memory_service.store_workflow(state)
    assert status == "SAVED", f"Expected SAVED, got {status}"
    
    # Sleep briefly to ensure ChromaDB writes it properly
    time.sleep(1)
    
    # 2. Search for the workflow
    print("2. Searching memory for similar queries...")
    search_query = "quantum cryptography threats"
    results = memory_service.search_workflows(search_query, top_k=5)
    
    assert results["count"] >= 1, "No results found."
    found_test_memory = False
    
    for i, mem in enumerate(results["memories"]):
        print(f"   Match {i+1} (Score: {results['scores'][i]:.4f}): {mem['workflow_id']} - {mem['user_query']}")
        if mem["workflow_id"] == test_workflow_id:
            found_test_memory = True
            
    assert found_test_memory, "Test memory was not retrieved by semantic search."
    
    # 3. Retrieve all workflows and check count
    print("3. Retrieving all workflows...")
    all_workflows = memory_service.get_all_workflows()
    assert len(all_workflows) >= 1, "Expected at least 1 workflow in memory."
    print(f"   Total workflows stored: {len(all_workflows)}")
    
    # 4. Delete the test workflow
    print(f"4. Deleting workflow {test_workflow_id}...")
    success = memory_service.delete_workflow(test_workflow_id)
    assert success, "Failed to delete test workflow."
    
    # Sleep briefly
    time.sleep(1)
    
    # 5. Verify deletion
    print("5. Verifying deletion...")
    all_workflows_after = memory_service.get_all_workflows()
    assert len(all_workflows_after) == len(all_workflows) - 1, "Deletion did not decrement workflow count."
    
    deleted_still_exists = any(w["workflow_id"] == test_workflow_id for w in all_workflows_after)
    assert not deleted_still_exists, "Deleted workflow still found in list."
    
    print("ALL TESTS PASSED! ?")


if __name__ == "__main__":
    test_memory_service()
