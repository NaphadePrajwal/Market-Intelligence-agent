import os
import sys
import time
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

BASE_URL = "http://127.0.0.1:8000"

def run_test():
    print("==================================================")
    print("  QA E2E VALIDATION: Human-in-the-Loop (HITL)")
    print("==================================================")

    # 1. Start a new workflow
    print("\n1. Submitting research topic...")
    res = requests.post(
        f"{BASE_URL}/api/research",
        json={"topic": "Test HITL Workflow " + str(time.time())}
    )
    if res.status_code != 200:
        print(f"FAILED to start workflow: {res.text}")
        sys.exit(1)
        
    data = res.json()
    workflow_id = data["workflow_id"]
    print(f"Workflow ID: {workflow_id}")

    # 2. Poll for HITL pause (max 300 attempts * 5s = 1500s)
    print("\n2. Polling for HITL Pause (WAITING_APPROVAL)...")
    paused = False
    for i in range(300): # wait up to 300 * 5 = 1500 seconds
        time.sleep(5)
        st_res = requests.get(f"{BASE_URL}/api/workflow/{workflow_id}")
        if st_res.status_code == 200:
            st = st_res.json()["workflow_status"]
            print(f"   Status: {st}")
            if st == "waiting_approval":
                paused = True
                break
            elif st in ["completed", "failed", "cancelled"]:
                print(f"Workflow ended prematurely with status: {st}")
                sys.exit(1)
                
    if not paused:
        print("FAILED: Workflow never reached WAITING_APPROVAL.")
        sys.exit(1)
        
    print("\n[SUCCESS] Workflow paused successfully!")

    # 3. Test Dashboard Stats API (Pending)
    print("\n3. Checking /api/reviews/stats endpoint...")
    stats_res = requests.get(f"{BASE_URL}/api/reviews/stats")
    if stats_res.status_code == 200:
        stats = stats_res.json()
        print(f"   Stats: {stats}")
        if stats["pending"] < 1:
            print("FAILED: Stats does not reflect pending review.")
            sys.exit(1)
    else:
        print(f"FAILED to get stats: {stats_res.text}")
        sys.exit(1)

    # 4. Request Revision
    print("\n4. Testing 'Request Revision' action...")
    rev_res = requests.post(
        f"{BASE_URL}/api/reviews/{workflow_id}/request-revision",
        json={"reviewer": "QA Automation", "comments": "Fix the formatting."}
    )
    if rev_res.status_code != 200:
        print(f"FAILED to request revision: {rev_res.text}")
        sys.exit(1)
        
    print("Revision requested. Waiting for workflow to loop back to WAITING_APPROVAL...")
    
    # 5. Poll until workflow pauses again
    paused_again = False
    for i in range(120):
        time.sleep(5)
        st_res = requests.get(f"{BASE_URL}/api/workflow/{workflow_id}")
        if st_res.status_code == 200:
            st = st_res.json()["workflow_status"]
            print(f"   Status: {st}")
            if st == "waiting_approval":
                paused_again = True
                break
                
    if not paused_again:
        print("FAILED: Workflow didn't loop back to WAITING_APPROVAL after revision.")
        sys.exit(1)

    print("\n[SUCCESS] Revision loop successful!")

    # 6. Check History for Revision
    st_res = requests.get(f"{BASE_URL}/api/workflow/{workflow_id}")
    state = st_res.json()
    history = state.get("approval_history", [])
    if len(history) < 1 or history[0]["decision"] != "REVISION_REQUESTED":
         print(f"FAILED: Approval history missing or incorrect after revision: {history}")
         sys.exit(1)

    # 7. Approve the workflow
    print("\n7. Testing 'Approve' action...")
    app_res = requests.post(
        f"{BASE_URL}/api/reviews/{workflow_id}/approve",
        json={"reviewer": "QA Automation", "comments": "Looks good now."}
    )
    if app_res.status_code != 200:
        print(f"FAILED to approve: {app_res.text}")
        sys.exit(1)

    # 8. Check Dashboard Stats API (History updated)
    print("\n8. Checking /api/reviews/stats endpoint after approval...")
    stats_res = requests.get(f"{BASE_URL}/api/reviews/stats")
    if stats_res.status_code == 200:
        stats = stats_res.json()
        print(f"   Stats: {stats}")
        if stats["approved"] < 1 or stats["revisions"] < 1:
            print("FAILED: Stats does not reflect approved and revision counts.")
            sys.exit(1)
    else:
        print(f"FAILED to get stats: {stats_res.text}")
        sys.exit(1)

    # 9. Wait for Completion
    print("Workflow approved. Waiting for completion...")
    completed = False
    for i in range(60):
        time.sleep(5)
        st_res = requests.get(f"{BASE_URL}/api/workflow/{workflow_id}")
        if st_res.status_code == 200:
            st = st_res.json()["workflow_status"]
            print(f"   Status: {st}")
            if st == "completed":
                completed = True
                break
            
    if not completed:
        print("FAILED: Workflow didn't reach 'completed' after approval.")
        sys.exit(1)

    print("\n[SUCCESS] Workflow reached COMPLETED!")
    print("QA E2E Validation PASSED.")

if __name__ == "__main__":
    run_test()
