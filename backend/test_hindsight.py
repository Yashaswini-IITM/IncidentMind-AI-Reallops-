
import os
from dotenv import load_dotenv
from hindsight_client import Hindsight

from pathlib import Path

load_dotenv(Path(__file__).resolve().parent / ".env")

client = Hindsight(
    base_url=os.environ["HINDSIGHT_BASE_URL"],
    api_key=os.environ["HINDSIGHT_API_KEY"]
)

BANK_ID = os.environ["HINDSIGHT_BANK_ID"]

try:
    # Create memory bank
    client.create_bank(
        bank_id=BANK_ID,
        name="IncidentMind AI"
    )

    print("Memory bank created successfully!")

    # Store a synthetic test incident
    client.retain(
        bank_id=BANK_ID,
        content=(
            "Demo incident INC-001: Payment API returned "
            "HTTP 503 due to database connection pool "
            "exhaustion. Resolved using runbook RB-008."
        )
    )

    print("Memory stored successfully!")

    # Retrieve memory
    result = client.recall(
        bank_id=BANK_ID,
        query="Payment API 503 database error"
    )

    print("Hindsight connected successfully!")

    for memory in result.results:
        print(memory.text)

except Exception as e:
    print("Hindsight connection failed:", e)

finally:
    client.close()

