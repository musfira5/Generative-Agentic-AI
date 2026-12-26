
import os

# Project paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VECTOR_STORE_DIR = os.path.join(
    BASE_DIR, "vector_store"
)

INDEX_PATH = os.path.join(
    VECTOR_STORE_DIR, "index.faiss"
)

CHUNKS_PATH = os.path.join(
    VECTOR_STORE_DIR, "chunks.json"
)

# Embedding model
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Groq model
GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-20b"
)

# Retrieval settings
TOP_K = 3

# Minimum cosine similarity score
MIN_SIMILARITY = 0.35

# Exclude staff-only document chunks
BLOCKED_SOURCE_KEYWORDS = [
    "faculty guideline"
]

# Fallback response
FALLBACK_MESSAGE = (
    "I couldn't find this in the university documents"
)
