"""Stockage SQLite des documents et des chunks (texte, métadonnées, vecteur)."""
import hashlib
import os
import sqlite3
import threading
import time
import uuid
from typing import List, Optional

import numpy as np

from .documents import Chunk

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, source TEXT NOT NULL,
  sha256 TEXT NOT NULL, added_at REAL NOT NULL, embedder TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ord INTEGER NOT NULL, page INTEGER, heading TEXT NOT NULL, text TEXT NOT NULL, vec BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id);
"""


class StoredChunk:
    __slots__ = ("id", "doc_id", "doc_name", "source", "ord", "page", "heading", "text")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw[k])


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()
        self.version = 0  # incrémenté à chaque modification : invalide les index en mémoire

    def add_document(self, name: str, source: str, raw: bytes, chunks: List[Chunk], vectors: np.ndarray, embedder: str) -> str:
        doc_id = uuid.uuid4().hex[:12]
        sha = hashlib.sha256(raw).hexdigest()
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO documents VALUES (?,?,?,?,?,?)", (doc_id, name, source, sha, time.time(), embedder)
            )
            self.db.executemany(
                "INSERT INTO chunks (doc_id, ord, page, heading, text, vec) VALUES (?,?,?,?,?,?)",
                [
                    (doc_id, i, c.page, c.heading, c.text, vectors[i].astype(np.float32).tobytes())
                    for i, c in enumerate(chunks)
                ],
            )
            self.version += 1
        return doc_id

    def find_by_hash(self, raw: bytes) -> Optional[str]:
        row = self.db.execute("SELECT id FROM documents WHERE sha256=?", (hashlib.sha256(raw).hexdigest(),)).fetchone()
        return row[0] if row else None

    def delete_document(self, doc_id: str) -> bool:
        with self.lock, self.db:
            cur = self.db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            self.version += 1
            return cur.rowcount > 0

    def documents(self) -> list:
        rows = self.db.execute(
            "SELECT d.id, d.name, d.source, d.added_at, d.embedder, COUNT(c.id) "
            "FROM documents d LEFT JOIN chunks c ON c.doc_id = d.id GROUP BY d.id ORDER BY d.added_at"
        ).fetchall()
        return [
            {"id": r[0], "name": r[1], "source": r[2], "added_at": r[3], "embedder": r[4], "chunks": r[5]}
            for r in rows
        ]

    def load_all(self):
        """Renvoie (liste de StoredChunk, matrice des vecteurs)."""
        rows = self.db.execute(
            "SELECT c.id, c.doc_id, d.name, d.source, c.ord, c.page, c.heading, c.text, c.vec "
            "FROM chunks c JOIN documents d ON d.id = c.doc_id ORDER BY c.id"
        ).fetchall()
        chunks = [
            StoredChunk(id=r[0], doc_id=r[1], doc_name=r[2], source=r[3], ord=r[4], page=r[5], heading=r[6], text=r[7])
            for r in rows
        ]
        vecs = np.vstack([np.frombuffer(r[8], dtype=np.float32) for r in rows]) if rows else np.zeros((0, 1), dtype=np.float32)
        return chunks, vecs
