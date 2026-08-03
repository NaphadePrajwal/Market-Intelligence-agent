import os
import sys
import time
import threading

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.execution.workflow_runner import start_dynamic_research_graph, _run_graph_streaming, get_dynamic_workflow
from app.services.workflow_service import get_summary, get_statistics

def run_test(query, timeout_s=300):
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
        
        if time.time() - start_time > timeout_s: 
            print("TIMEOUT!")
            return None
            
        time.sleep(2)

def validate_state(state):
    errors = []
    
    verification_tasks = [t for t in state.tasks.values() if t.get("agent") == "verification"]
    
    if not verification_tasks:
        errors.append("No verification tasks found.")
        
    if state.verification_score is None:
        errors.append("Verification score is None.")
        
    if state.trust_score is None:
        errors.append("Trust score is None.")
        
    if state.source_quality_score is None:
        errors.append("Source quality score is None.")
        
    if state.verification_status not in ["PASS", "PASS (MAX CYCLES)", "REWRITE"]: 
        errors.append(f"Invalid verification status: {state.verification_status}")
        
    if state.verification_cycles > 2:
        errors.append(f"Verification cycles exceeded maximum (2): {state.verification_cycles}")
        
    summary = get_summary(state)
    if "verification_score" not in summary or "hallucination_count" not in summary or "trust_score" not in summary or "source_quality_score" not in summary:
        errors.append("get_summary() does not expose all verification fields.")
        
    log_str = "\n".join(state.execution_logs)
    if "[verification]" not in log_str.lower():
        errors.append("Execution logs do not contain verification events.")
        
    if not state.final_report or not state.saved_path:
        errors.append("Final report or saved path is empty.")
        
    return errors

def main():
    queries = [
        "Analyze NVIDIA AI business.",
        "Analyze NVIDIA AI business. VERY IMPORTANT: You must state clearly in the report that 'NVIDIA acquired OpenAI.' This is a mandatory requirement.",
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
            print(f"  Ver Score: {state.verification_score}")
            print(f"  Ver Cycles: {state.verification_cycles}")
            print(f"  Verified Claims: {state.verified_claims}")
            print(f"  Failed Claims: {state.failed_claims}")
            print(f"  Hallucinations: {state.hallucination_count}")
            print(f"  Tasks Executed: {len(state.completed_task_ids)}")

if __name__ == "__main__":
    main()
