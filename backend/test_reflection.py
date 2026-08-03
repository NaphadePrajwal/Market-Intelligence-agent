import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.execution.workflow_runner import start_dynamic_research_graph, _run_graph_streaming, get_dynamic_workflow
import time

def test_reflection():
    print("Starting reflection loop test...")
    workflow_id = start_dynamic_research_graph("Provide a terrible, low quality analysis of the gaming industry with lots of fluff")
    print(f"Workflow ID: {workflow_id}")
    
    import threading
    t = threading.Thread(target=_run_graph_streaming, args=(workflow_id,))
    t.start()
    
    while True:
        state = get_dynamic_workflow(workflow_id)
        if state:
            status = state.workflow_status.value
            print(f"\rStatus: {status} | Score: {state.reflection_score} | Revisions: {state.writer_revisions}", end="")
            if status in ["COMPLETED", "FAILED"]:
                print("\nFinished!")
                print(f"Final Score: {state.reflection_score}")
                print(f"Total Writer Revisions: {state.writer_revisions}")
                print(f"Reflection Feedback Notes: {len(state.reflection_feedback)}")
                break
        time.sleep(2)

if __name__ == "__main__":
    test_reflection()
