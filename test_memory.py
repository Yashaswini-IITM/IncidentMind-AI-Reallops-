
from memory import save_incident, find_similar_incidents

incident = """
Incident ID: INC001
Service: Database
Severity: Critical
Error: Database connection timeout
Root cause: Connection pool exhaustion

Failed attempt:
Restarting the application did not permanently fix the issue.

Successful resolution:
Corrected the database connection pool configuration.

Outcome: Resolved

Lesson learned:
Check connection pool utilization before restarting
the application.
"""

print("Connecting IncidentMind AI to Hindsight...")

save_incident(incident)

print("Incident stored successfully!")

print("\nSearching historical memories...")

results = find_similar_incidents(
    "Database connection timeout and connection pool issues"
)

if results:
    print("\nRelevant memories found:")

    for i, result in enumerate(results, 1):
        print(f"\nMemory {i}:")
        print(result)
else:
    print("No memories found yet.")
