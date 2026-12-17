
import json
from pathlib import Path
from memory import save_incident

DATA_FILE = (
    Path(__file__).parent
    / "data"
    / "sample_incidents.json"
)


def load_historical_incidents():
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        incidents = json.load(file)

    successful = 0
    failed = 0

    print("Loading historical incidents into Hindsight...")

    for incident in incidents:
        incident_id = incident.get("incident_id", "Unknown")

        try:
            content = json.dumps(incident, indent=2)

            save_incident(content)

            successful += 1
            print(f"[SUCCESS] Stored {incident_id}")

        except Exception as error:
            failed += 1
            print(f"[FAILED] {incident_id}: {error}")

    print("\nLoading complete!")
    print(f"Successfully stored: {successful}")
    print(f"Failed: {failed}")


if __name__ == "__main__":
    load_historical_incidents()
