from engine.decision_strategies.base_decisions import BaseDecision


class HardwareDecision(BaseDecision):

    def decide(self, incident, rule, policy):
        actions = [
            action.get("action_type")
            for action in (rule.get("actions") or [])
            if isinstance(action, dict) and action.get("action_type")
        ]

        if "alert" in actions or "send-notification" in actions:
            return {
                "decision": "NOTIFY",
                "Selected_action": "send-notification",
                "all_actions": actions,
                "reason": "Hardware health threshold violation detected",
            }

        return {
            "decision": "NO_ACTION",
            "Selected_action": None,
            "all_actions": actions,
            "reason": "No alert or notification action configured",
        }
