import re
from difflib import SequenceMatcher
import os
from dotenv import load_dotenv
from hindsight_client import Hindsight

load_dotenv()

BANK_ID = os.environ["HINDSIGHT_BANK_ID"]


def get_client():
    return Hindsight(
        base_url=os.environ["HINDSIGHT_API_URL"],
        api_key=os.environ["HINDSIGHT_API_KEY"]
    )


# Store an incident
def save_incident(incident):
    with get_client() as client:
        return client.retain(
            bank_id=BANK_ID,
            content=incident
        )


# Retrieve historical incidents


def find_similar_incidents(query, limit=10):
    with get_client() as client:
        result = client.recall(
            bank_id=BANK_ID,
            query=query
        )

        unique_memories = []
        seen = []

        for memory in result.results:
            text = memory.text.strip()

            normalized = text.lower().split("|")[0]

            normalized = re.sub(
                r"\b\d{4}-\d{2}-\d{2}\b",
                "",
                normalized
            )

            normalized = " ".join(normalized.split())

            if not normalized:
                continue

            duplicate = any(
                SequenceMatcher(
                    None, normalized, previous
                ).ratio() >= 0.90
                for previous in seen
            )

            if not duplicate:
                seen.append(normalized)
                unique_memories.append(text)

        return unique_memories[:limit]



# Learn from feedback
def record_feedback(incident_id, attempted_fix, outcome, lesson):
    feedback = f"""
    Incident ID: {incident_id}
    Attempted fix: {attempted_fix}
    Outcome: {outcome}
    Lesson learned: {lesson}
    """

    return save_incident(feedback)
