
from memory import find_similar_incidents

results = find_similar_incidents(
    "What worked and what failed during the database timeout incident?"
)

for i, result in enumerate(results, 1):
    print(f"\nMemory {i}:")
    print(result)
