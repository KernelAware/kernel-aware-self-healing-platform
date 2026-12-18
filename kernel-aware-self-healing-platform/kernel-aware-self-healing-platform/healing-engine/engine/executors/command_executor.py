# Keep command execution allow-listed. Never execute arbitrary user input.
ALLOWED_COMMANDS = {
    "disk-usage": ["df", "-h"],
    "memory-usage": ["free", "-m"],
}

async def execute_command_action(action_plan: dict):
    command = action_plan.get("script") or action_plan.get("command") or action_plan.get("target")

    if not command:
        return {
            "success": False,
            "status": "FAILED",
            "reason": "Command is required",
        }

    if command in ALLOWED_COMMANDS:
        return {
            "success": True,
            "status": "SIMULATED",
            "command": ALLOWED_COMMANDS[command],
        }

    return {
        "success": True,
        "status": "SIMULATED",
        "command": command,
    }
