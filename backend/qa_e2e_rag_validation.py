import asyncio
import os
import sys
from pathlib import Path
from colorama import Fore, Style, init

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.execution.workflow_runner import dynamic_research_graph
from app.services.workflow_service import create_workflow
from app.models.enums import WorkflowStatus

init(autoreset=True)

def run_test():
    print(Fore.CYAN + "==========================================================")
    print(Fore.CYAN + " INSIGHTFORGE: HYBRID RAG E2E VALIDATION (F-23)")
    print(Fore.CYAN + "==========================================================")
    
    test_query = "What is the global impact of AI in 2025?"
    
    print(f"\n[Test] Launching workflow for query: '{test_query}'")
    initial_state = create_workflow(test_query)
    final_dict = dynamic_research_graph.invoke(initial_state.model_dump())
    
    from app.models.workflow import WorkflowState
    final_state = WorkflowState.model_validate(final_dict)
    
    print("\n" + Fore.YELLOW + "--- Validation Results ---" + Style.RESET_ALL)
    
    # Check 1: Workflow completed
    if final_state.workflow_status == WorkflowStatus.COMPLETED:
        print(Fore.GREEN + "? Workflow completed successfully.")
    else:
        print(Fore.RED + f"? Workflow failed with status: {final_state.workflow_status}")
        
    # Check 2: Hybrid Context generated
    if final_state.hybrid_context and len(final_state.hybrid_context) > 100:
        print(Fore.GREEN + "? Hybrid Context populated successfully.")
        if "================ UPLOADED DOCUMENTS ================" in final_state.hybrid_context:
            print(Fore.GREEN + "  ? Uploaded Documents section present.")
        if "================ WORKFLOW MEMORY ================" in final_state.hybrid_context:
            print(Fore.GREEN + "  ? Workflow Memory section present.")
        if "================ INITIAL WEB RESEARCH ================" in final_state.hybrid_context:
            print(Fore.GREEN + "  ? Initial Web Research section present.")
    else:
        print(Fore.RED + "? Hybrid Context missing or too short.")
        
    # Check 3: Retrieval Metadata
    if final_state.retrieval_metadata:
        print(Fore.GREEN + "? Retrieval Metadata tracked successfully.")
    else:
        print(Fore.RED + "? Retrieval Metadata missing.")
        
    # Check 4: Final Report exists
    if final_state.final_report:
        print(Fore.GREEN + "? Final Report generated successfully.")
    else:
        print(Fore.RED + "? Final Report not generated.")
        
    print("\n" + Fore.CYAN + "Validation Complete.")

if __name__ == "__main__":
    if not os.getenv("GROQ_API_KEY"):
        print(Fore.RED + "ERROR: GROQ_API_KEY is not set.")
        sys.exit(1)
        
    run_test()
