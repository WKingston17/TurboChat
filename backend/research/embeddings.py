"""Plongements : hachage lexical (hors ligne, sans modèle) ou modèle réel via Ollama / API compatible OpenAI."""
import hashlib
import os
from typing import List

import numpy as np
import requests

from .text import terms


class HashingEmbedder:
    """
    Plongement par hachage de mots et de bigrammes. Il n'a aucune notion de
    sens : c'est un second signal lexical, stable et sans dépendance. Pour de
    la recherche sémantique, utiliser EMBEDDINGS=ollama ou openai.
    """

    def __init__(self, dim: int = 512):
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _one(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        toks = terms(text)
        feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
        for f in feats:
            d = hashlib.md5(f.encode("utf-8")).digest()
            vec[int.from_bytes(d[:4], "big") % self.dim] += 1.0 if d[4] % 2 == 0 else -1.0
        n = np.linalg.norm(vec)
        return vec / n if n else vec

    def embed(self, texts: List[str]) -> np.ndarray:
        return np.vstack([self._one(t) for t in texts]) if texts else np.zeros((0, self.dim), dtype=np.float32)


class OllamaEmbedder:
    def __init__(self, model: str, host: str):
        self.model, self.host = model, host.rstrip("/")
        self.name = f"ollama-{model}"

    def embed(self, texts: List[str]) -> np.ndarray:
        r = requests.post(f"{self.host}/api/embed", json={"model": self.model, "input": texts}, timeout=120)
        r.raise_for_status()
        return _unit(np.array(r.json()["embeddings"], dtype=np.float32))


class OpenAIEmbedder:
    def __init__(self, model: str, base_url: str, api_key: str):
        self.model, self.base_url, self.api_key = model, base_url.rstrip("/"), api_key
        self.name = f"openai-{model}"

    def embed(self, texts: List[str]) -> np.ndarray:
        r = requests.post(
            f"{self.base_url}/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts},
            timeout=120,
        )
        r.raise_for_status()
        rows = sorted(r.json()["data"], key=lambda d: d["index"])
        return _unit(np.array([d["embedding"] for d in rows], dtype=np.float32))


def _unit(m: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(m, axis=1, keepdims=True)
    n[n == 0] = 1
    return m / n


def make_embedder(env=os.environ):
    kind = env.get("EMBEDDINGS", "hashing").lower()
    if kind == "ollama":
        return OllamaEmbedder(env.get("EMBEDDING_MODEL", "nomic-embed-text"), env.get("OLLAMA_HOST", "http://127.0.0.1:11434"))
    if kind == "openai":
        return OpenAIEmbedder(
            env.get("EMBEDDING_MODEL", "text-embedding-3-small"),
            env.get("LLM_BASE_URL", "https://api.openai.com/v1"),
            env.get("LLM_API_KEY", ""),
        )
    return HashingEmbedder()
