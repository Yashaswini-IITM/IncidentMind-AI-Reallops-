
import json
import sys

from services.hindsight_service import recall_incidents
from services.redact import redact

def retrieve_memory(query):
    memories = recall_incidents(redact(query))

    return {
        "provider": "Hindsight",
        "query": redact(query),
        "total_memories": len(memories),
        "memories": [
            redact(str(memory))
            for memory in memories[:5]
        ]
    }

if __name__ == "__main__":
    query = " ".join(sys.argv[1:]).strip()

    if not query:
        print("Please provide an incident description.")
        sys.exit(1)

    try:
        result = retrieve_memory(query)
        print(json.dumps(result, indent=2))

    except Exception as exc:
        print("Error:", type(exc).__name__)
        sys.exit(1)
