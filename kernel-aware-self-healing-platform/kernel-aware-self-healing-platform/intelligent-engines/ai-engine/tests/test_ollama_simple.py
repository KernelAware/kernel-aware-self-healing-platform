from app.clients.ollama_client import OllamaClient

client = OllamaClient()

response = client.chat([
    {
        "role": "system",
        "content": "You are an infrastructure investigation assistant. Return valid JSON only."
    },
    {
        "role": "user",
        "content": """
        Investigate this infrastructure event:

        Metric: system_memory_usage_percent
        Observed value: 61.4
        Severity: high

        Return this JSON structure:
        {
            "status": "needs_more_data",
            "summary": "Your analysis",
            "root_cause": null,
            "confidence": 0.0,
            "evidence": [],
            "recommendations": [],
            "limitations": []
        }
        """
    }
])

print("\n========== OLLAMA RESPONSE ==========")
print(response)
print("=====================================")