from __future__ import annotations

import hashlib
from typing import List

import numpy as np

from config.settings import settings
from utils.deepseek_client import deepseek_embed, deepseek_enabled


def _deterministic_fallback_embedding(text: str, dim: int) -> List[float]:
    """
    Fallback embedding if no embedding provider is configured.
    This is NOT semantically strong, but keeps the system runnable offline.
    """
    h = hashlib.sha256(text.encode("utf-8")).digest()
    seed = int.from_bytes(h[:8], "little", signed=False)
    rng = np.random.default_rng(seed)
    vec = rng.normal(size=(dim,)).astype(np.float32)
    vec /= np.linalg.norm(vec) + 1e-12
    return vec.tolist()


async def embed_text(text: str) -> List[float]:
    text = (text or "").strip()
    dim = int(settings.embedding_dim)
    if not text:
        return _deterministic_fallback_embedding("empty", dim)
    # Try DeepSeek embeddings if configured; fall back gracefully on any error.
    if deepseek_enabled():
        try:
            vec = await deepseek_embed(text)
            if isinstance(vec, list) and vec:
                if len(vec) == dim:
                    return vec
                # Dimension mismatch: still return what we got.
                return vec
        except Exception:
            # Swallow remote errors and fall back to deterministic vectors.
            pass

    return _deterministic_fallback_embedding(text, dim)

