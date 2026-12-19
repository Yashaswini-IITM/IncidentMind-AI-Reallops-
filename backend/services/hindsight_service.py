
import os
from services.redact import redact
from dotenv import load_dotenv
from hindsight_client import Hindsight

from pathlib import Path

load_dotenv(
    Path(__file__).resolve().parents[1] / ".env"
)

BANK_ID = os.getenv(
    "HINDSIGHT_BANK_ID", "incidentmind-ai"
)

client = Hindsight(
    base_url=os.environ["HINDSIGHT_BASE_URL"],
    api_key=os.environ["HINDSIGHT_API_KEY"],
    timeout=60.0
)


# Store verified incident knowledge

def retain_incident(incident):
    content = f"""
    Incident ID: {incident.get('incident_id', '')}
    Title: {incident.get('title', '')}
    Service: {incident.get('service', '')}
    Environment: {incident.get('environment', '')}
    Severity: {incident.get('severity', '')}
    Status: {incident.get('status', '')}

    Description: {incident.get('description', '')}
    Symptoms: {incident.get('symptoms', '')}

    Verified Root Cause:
    {incident.get('root_cause', '')}

    Troubleshooting Steps:
    {incident.get('troubleshooting_steps', '')}

    Failed Attempts:
    {incident.get('failed_attempts', '')}

    Successful Resolution:
    {incident.get('successful_resolution', '')}

    Runbooks:
    {incident.get('runbooks', [])}

    Resolved At:
    {incident.get('resolved_at', '')}
    """

    return client.retain(
        bank_id=BANK_ID,
        content=redact(content)
    )



# Retrieve similar historical incidents
def recall_incidents(query):
    result = client.recall(
        bank_id=BANK_ID,
        query=redact(query)
    )

    return [
        memory.text
        for memory in result.results
    ]


# Generate memory-based recommendations
def reflect_incident(query):
    response = client.reflect(
        bank_id=BANK_ID,
        query=(
            "Analyze this incident using verified historical "
            "knowledge. Identify relevant previous incidents, "
            "possible root causes and recommended actions. "
            "Do not invent historical evidence. "
            "Require engineer verification.\n\n"
            + redact(query)
        )
    )

    return response.text

