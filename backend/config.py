import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://nirnithareddynalivela_db_user:Nirni@cluster0.7071eab.mongodb.net/")
    MONGO_DB = os.getenv("MONGO_DB", "incidentmind")
    JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
    JWT_EXP_HOURS = int(os.getenv("JWT_EXP_HOURS", "12"))
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")]
    RATELIMIT_ENABLED = True
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
    OPENAI_EMBED_MODEL = os.getenv("OPENAI_EMBED_MODEL", "text-embedding-3-small")
    EMBED_DIM = int(os.getenv("EMBED_DIM", "512"))
    VECTOR_BACKEND = os.getenv("VECTOR_BACKEND", "auto")
    VECTOR_INDEX = os.getenv("VECTOR_INDEX", "incident_memory_vector")
