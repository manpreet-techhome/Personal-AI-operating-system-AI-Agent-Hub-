"""Embeddings — uses Ollama's embedding model when present,
otherwise a built-in hash-based embedder (always works, zero cost)."""
import hashlib
import json
import math
import urllib.request

import numpy as np

from core import config

DIM = 384


def _hash_embed(text: str) -> list[float]:
    vec = np.zeros(DIM, dtype=np.float32)
    tokens = re_tokens(text)
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        idx = h % DIM
        sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
        vec[idx] += sign
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return vec.tolist()


import re
def re_tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_]{2,}", text.lower())


def _ollama_embed(text: str) -> list[float] | None:
    try:
        payload = json.dumps({"model": config.EMBED_MODEL, "prompt": text}).encode()
        req = urllib.request.Request(
            f"{config.OLLAMA_HOST}/api/embeddings", data=payload,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode()).get("embedding")
    except Exception:
        return None


def embed(text: str) -> list[float]:
    if not text:
        return [0.0] * DIM
    vec = _ollama_embed(text) if config.EMBED_MODEL else None
    if vec:
        return vec
    return _hash_embed(text)


def cosine(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    if va.size == 0 or vb.size == 0:
        return 0.0
    d = float(np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-9))
    return float(np.clip(d, -1.0, 1.0))
