
from memory import find_similar_incidents

scenarios = [
    "Database connection timeout",
    "Application crashing due to high memory usage",
    "Users unable to log in",
    "API returning 503 errors",
    "Disk space exhausted",
    "Previously failed incident resolutions"
]

for scenario in scenarios:
    print("\n" + "=" * 60)
    print("INCIDENT:", scenario)
    print("=" * 60)

    results = find_similar_incidents(scenario)

    if results:
        for i, result in enumerate(results[:5], 1):
            print(f"\nMemory {i}: {result}")
    else:
        print("No memories found.")
