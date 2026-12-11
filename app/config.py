import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # GROQ_API_KEY is preferred. OPENAI_API_KEY remains a compatibility fallback.
    API_KEY = os.getenv("GROQ_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.groq.com/openai/v1")
    MODEL = os.getenv("OPENAI_MODEL", "openai/gpt-oss-120b")
    DATABASE_PATH = os.getenv("DATABASE_PATH", "./data/companion.db")
    MAX_TOOL_ROUNDS = int(os.getenv("MAX_TOOL_ROUNDS", "5"))
    VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "./data/vector_memory")
    VECTOR_MODEL = os.getenv(
        "VECTOR_MODEL",
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    )
    VECTOR_MEMORY_ENABLED = os.getenv("VECTOR_MEMORY_ENABLED", "true").lower() in {"1", "true", "yes", "on"}

    # Voice Engine v6 (local/offline inference)
    STT_MODEL = os.getenv("STT_MODEL", "base")
    STT_LANGUAGE = os.getenv("STT_LANGUAGE", "uz")
    STT_DEVICE = os.getenv("STT_DEVICE", "cpu")
    STT_COMPUTE_TYPE = os.getenv("STT_COMPUTE_TYPE", "int8")
    TTS_MODEL = os.getenv("TTS_MODEL", "edge")
    TTS_VOICE = os.getenv("TTS_VOICE", "m1")
    TTS_MANNER = os.getenv("TTS_MANNER", "warm")

settings = Settings()
