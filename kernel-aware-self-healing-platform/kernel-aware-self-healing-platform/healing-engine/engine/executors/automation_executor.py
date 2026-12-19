from ansible_runner import run_playbook

async def execute_automation_action(action_plan: dict):
    playbook_data = {
        "target_host": f"system_{action_plan['system_id']}",
        "automation_name": action_plan.get("target", "health_check"),
    }

    script_content = action_plan.get("script") or action_plan.get("script_content")
    if script_content:
        playbook_data["script_content"] = script_content

    return run_playbook(
        "ansible_playbooks/playbooks/run_automation.yml",
        playbook_data,
    )
