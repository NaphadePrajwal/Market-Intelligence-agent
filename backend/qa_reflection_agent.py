import os
import sys
import time
import threading

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.execution.workflow_runner import start_dynamic_research_graph, _run_graph_streaming, get_dynamic_workflow
from app.services.workflow_service import get_summary, get_statistics

def run_test(query, expected_loops=False):
    print(f"\n==================================================")
    print(f"RUNNING TEST QUERY: '{query}'")
    print(f"==================================================")
    
    workflow_id = start_dynamic_research_graph(query)
    
    t = threading.Thread(target=_run_graph_streaming, args=(workflow_id,))
    t.start()
    
    start_time = time.time()
    last_status = None
    
    while True:
        state = get_dynamic_workflow(workflow_id)
        if state:
            current_status = state.workflow_status.value
            if current_status != last_status:
                print(f"[{time.time() - start_time:.1f}s] Status changed to: {current_status}")
                last_status = current_status
            
            if current_status in ["COMPLETED", "FAILED"]:
                t.join()
                return state
        
        if time.time() - start_time > 600: # 10 minute timeout
            print("TIMEOUT!")
            return None
            
        time.sleep(2)

def validate_state(state):
    errors = []
    
    # 1. Reflection Agent executes after Writer
    # We can check tasks. The reflection task should depend on writer.
    reflection_tasks = [t for t in state.tasks.values() if t.get("agent") == "reflection"]
    writer_tasks = [t for t in state.tasks.values() if t.get("agent") == "writer"]
    
    if not reflection_tasks:
        errors.append("No reflection tasks found.")
    else:
        # Check dependencies of the first reflection task
        r_task = reflection_tasks[0]
        if not r_task.get("depends_on"):
            errors.append("Reflection task has no dependencies (should depend on writer).")
        
    # 2. Reflection generates structured quality scores
    if state.reflection_score is None:
        errors.append("Reflection score is None.")
        
    # 3. Reflection returns PASS or REWRITE correctly
    if state.quality_status not in ["PASS", "PASS (MAX CYCLES)", "REWRITE"]: # Note: if it finishes, it's usually PASS or PASS (MAX CYCLES)
        errors.append(f"Invalid quality status: {state.quality_status}")
        
    # 4. Writer receives structured feedback (if revisions > 0)
    if state.writer_revisions > 0:
        if not state.reflection_feedback:
            errors.append("Writer revisions occurred but no reflection feedback was stored.")
            
    # 5. Reflection loops execute correctly
    if state.writer_revisions > 0:
        if len(writer_tasks) < 2:
            errors.append("Writer revisions > 0 but only 1 writer task found.")
            
    # 6. Maximum reflection cycles are enforced
    if state.reflection_cycles > 3:
        errors.append(f"Reflection cycles exceeded maximum (3): {state.reflection_cycles}")
        
    # 7. Workflow State stores reflection data
    # (Verified by accessing state attributes above)
    
    # 8. Dashboard / APIs expose reflection fields
    summary = get_summary(state)
    if "reflection_score" not in summary or "quality_status" not in summary:
        errors.append("get_summary() does not expose reflection fields.")
        
    # 10. Logs contain reflection events
    log_str = "\n".join(state.execution_logs)
    if "[reflection]" not in log_str.lower():
        errors.append("Execution logs do not contain reflection events.")
        
    # 12. Final report is generated successfully
    if not state.final_report or not state.saved_path:
        errors.append("Final report or saved path is empty.")
        
    return errors

def main():
    queries = [
        "Write a very short report on AI.",
        "Analyze the global Generative AI market with statistics, trends, competitors, opportunities, and future outlook.",
        "Compare NVIDIA and AMD AI chips."
    ]
    
    results = {}
    
    for q in queries:
        state = run_test(q)
        if not state:
            results[q] = {"status": "TIMEOUT", "errors": ["Execution timed out"]}
            continue
            
        if state.workflow_status.value == "FAILED":
            errors = ["Workflow FAILED"] + state.errors
            results[q] = {"status": "FAILED", "errors": errors}
            continue
            
        val_errors = validate_state(state)
        
        results[q] = {
            "status": "PASS" if not val_errors else "VALIDATION_FAILED",
            "errors": val_errors,
            "state": state
        }
        
    print("\n\n==================================================")
    print("FINAL QA RESULTS")
    print("==================================================")
    for q, res in results.items():
        print(f"\nQuery: {q}")
        print(f"Result: {res['status']}")
        if res['errors']:
            print("Errors:")
            for e in res['errors']:
                print(f"  - {e}")
        else:
            state = res['state']
            print(f"  Score: {state.reflection_score}")
            print(f"  Cycles: {state.reflection_cycles}")
            print(f"  Quality: {state.quality_status}")
            print(f"  Tasks Executed: {len(state.completed_task_ids)}")

if __name__ == "__main__":
    main()
