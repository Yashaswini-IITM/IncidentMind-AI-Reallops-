"""Create the MongoDB Atlas Vector Search index used for memory retrieval. Run once on Atlas:  python create_vector_index.py
(Without Atlas the API falls back to in-app cosine search, so this is optional for local development.)"""
from pymongo.operations import SearchIndexModel

from app import create_app

app = create_app()
cfg = app.config
definition = {"fields": [
    {"type": "vector", "path": "embedding", "numDimensions": cfg["EMBED_DIM"], "similarity": "cosine"},
    *({"type": "filter", "path": p} for p in ("org_id", "status", "embedding_model", "type", "service")),
]}
app.db.incident_memories.create_search_index(model=SearchIndexModel(definition=definition, name=cfg["VECTOR_INDEX"], type="vectorSearch"))
print(f"Index '{cfg['VECTOR_INDEX']}' requested ({cfg['EMBED_DIM']} dimensions). It can take a minute to become queryable on Atlas.")
