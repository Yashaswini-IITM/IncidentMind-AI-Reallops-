
from memory import record_feedback, find_similar_incidents

print("Teaching IncidentMind AI a new lesson...")

record_feedback(
    incident_id="INC002",
    attempted_fix="Increasing database connection pool size",
    outcome="Failed",
    lesson="""
    Increasing the connection pool size did not resolve
    the timeout because the actual cause was a connection leak.

    The successful resolution was identifying and closing
    leaked database connections.

    Always investigate connection leaks before increasing
    the connection pool size.
    """
)

print("New experience stored successfully!")

print("\nTesting learned knowledge...")

results = find_similar_incidents(
    "Should I increase the connection pool size "
    "when experiencing database timeouts?"
)

for i, result in enumerate(results, 1):
    print(f"\nMemory {i}:")
    print(result)
