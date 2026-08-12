import sys
with open('app/agents/planner.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if line.strip() == '# ?? Handle Failure ??':
        break
    new_lines.append(line)

new_code = '''    # ?? Handle Failure ??
    if not workflow_plan:
        return {
            "failed_node": "planner",
            "errors": [f"Planner failed to generate a valid plan after {max_attempts} attempts: {error_msg}"],
            "execution_logs": [
                f"[{datetime.now().isoformat()}] [planner] FAILED: {error_msg}"
            ],
            "llm_routing_metadata": [router.get_active_config("planner")]
        }

    plan_dict = workflow_plan.model_dump()
    return {
        "planner_output": plan_dict,
        "execution_logs": [
            f"[{datetime.now().isoformat()}] [planner] Generated {len(plan_dict.get('tasks', []))} tasks."
        ],
        "task_status": {**state.get("task_status", {}), "planner": "completed"},
        "llm_routing_metadata": [router.get_active_config("planner")],
        "metadata": {
            **state.get("metadata", {}),
            "planner_duration_s": planning_duration
        }
    }
'''
with open('app/agents/planner.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
    f.write(new_code)
print('Fixed planner.py')
