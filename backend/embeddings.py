"""Text -> vector embeddings via Sentence-Transformers, used for the chatbot's semantic search."""
import os
import threading
from functools import lru_cache

from sentence_transformers import SentenceTransformer

EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# FastAPI runs the sync routes in a threadpool, so several requests can reach the
# first load at once. Transformers materialises weights off the meta device, which
# is not thread-safe: concurrent loads leave all but one model on meta and raise
# "Cannot copy out of meta tensor". Serialise the load; lru_cache alone does not.
_load_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load_model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDING_MODEL_NAME)


def get_model() -> SentenceTransformer:
    with _load_lock:
        return _load_model()


def embed_text(text: str) -> list[float]:
    model = get_model()
    return model.encode(text, normalize_embeddings=True).tolist()


def embed_texts(texts: list[str]) -> list[list[float]]:
    model = get_model()
    return model.encode(texts, normalize_embeddings=True).tolist()
