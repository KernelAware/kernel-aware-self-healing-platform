
from datetime import datetime, timedelta, timezone

from app.clients.loki_client import loki_client


end = datetime.now(timezone.utc)
start = end - timedelta(hours=1)

try:
    logs = loki_client.query_logs(
        system_id=3,
        start=start,
        end=end,
        limit=10,
        severity="error",
    )

    print(f"\nRetrieved {len(logs)} error logs\n")

    for log in logs:
        print("-" * 60)
        print("Timestamp:", log["timestamp"])
        print("Severity:", log["severity"])
        print("Message:", log["message"])

except Exception as error:
    print("Loki query failed:", error)
