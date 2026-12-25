
from app.tools.log_tools import collect_recent_logs


result = collect_recent_logs(
    system_id=3,
    minutes=60,
    severity="error",
    limit=10,
)

print("\nCollection Status:", result["status"])
print("System ID:", result["system_id"])
print("Total Logs:", result["total_logs"])

if result["error"]:
    print("Error:", result["error"])

for log in result["logs"]:
    print("-" * 60)
    print("Timestamp:", log["timestamp"])
    print("Severity:", log["severity"])
    print("Message:", log["message"])
