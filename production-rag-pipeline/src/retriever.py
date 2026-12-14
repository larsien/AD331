"""Chunking, corpus loading/fingerprinting, and persistent ChromaDB storage.

ChromaDB is configured with cosine distance: distance = 1 - cosine_similarity,
so distance 0 means identical and LARGER distance means LESS similar. Distance
is not similarity; Stage1Candidate carries both, clearly labeled.

Corpus sync is idempotent: chunks are upserted by deterministic chunk_id, a
stored SHA-256 fingerprint short-circuits unchanged corpora (no duplicate
chunks, no needless re-embedding), changed chunks are updated in place, and
removed chunks are deleted.
"""

import hashlib
import json
import os
import re
from collections.abc import Sequence
from pathlib import Path

from src.config import Settings
from src.schemas import DocumentChunk, ExecutionMode, Stage1Candidate

COLLECTION_NAME = "production_rag_docs"


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def split_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Deterministic paragraph packing with sliding-window carry-over."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        para_norm = _normalize_whitespace(para)
        if len(para_norm) > chunk_size:
            if current:
                chunks.append(current)
                current = ""
            start = 0
            step = max(1, chunk_size - overlap)
            while start < len(para_norm):
                end = min(len(para_norm), start + chunk_size)
                if end < len(para_norm):
                    # Prefer breaking at a whitespace boundary near the limit.
                    cut = para_norm.rfind(" ", start, end)
                    if cut > start:
                        end = cut
                chunk = para_norm[start:end].strip()
                if chunk:
                    chunks.append(chunk)
                if end >= len(para_norm):
                    break
                start = max(start + 1, end - overlap)
            continue
        candidate = f"{current} {para_norm}".strip() if current else para_norm
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = para_norm
    if current:
        chunks.append(current)
    return [c for c in chunks if c]


def chunk_document(
    source: str, text: str, title: str, chunk_size: int, overlap: int
) -> list[DocumentChunk]:
    stem = Path(source).stem
    out: list[DocumentChunk] = []
    for i, piece in enumerate(split_text(text, chunk_size, overlap)):
        out.append(
            DocumentChunk(
                chunk_id=f"{stem}-c{i:03d}",
                source=source,
                title=title,
                content=piece,
                chunk_index=i,
                metadata={
                    "source": source,
                    "title": title,
                    "chunk_index": str(i),
                },
            )
        )
    return out


def corpus_fingerprint(chunks: Sequence[DocumentChunk]) -> str:
    lines = []
    for chunk in sorted(chunks, key=lambda c: c.chunk_id):
        digest = hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()
        lines.append(f"{chunk.chunk_id}:{digest}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def load_documents(
    docs_dir: Path, chunk_size: int = 800, overlap: int = 120
) -> tuple[list[DocumentChunk], str]:
    chunks: list[DocumentChunk] = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = path.stem
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("# ") and "SYNTHETIC" not in stripped:
                title = stripped[2:].strip()
                break
        chunks.extend(chunk_document(path.name, text, title, chunk_size, overlap))
    return chunks, corpus_fingerprint(chunks)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9\-]+", text.lower())


class DeterministicEmbeddingFunction:
    """Offline hashed bag-of-words embedding (MOCK mode / tests only).

    NOT semantic: it gives deterministic lexical overlap vectors so tests run
    offline with no model download. LIVE mode uses the real
    sentence-transformers embedding function instead.
    """

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    # ChromaDB embedding-function protocol (current chromadb versions).
    def name(self) -> str:
        return "deterministic-hash"

    def get_config(self) -> dict[str, object]:
        return {"dim": self.dim}

    @staticmethod
    def build_from_config(config: dict) -> "DeterministicEmbeddingFunction":
        return DeterministicEmbeddingFunction(dim=int(config.get("dim", 384)))

    @staticmethod
    def validate_config(config: dict) -> None:
        if "dim" in config and not isinstance(config["dim"], int):
            raise ValueError("dim must be an int")

    def embed_query(self, input: list[str]) -> list[list[float]]:
        return self(input)

    def is_legacy(self) -> bool:
        return False

    def default_space(self) -> str:
        return "cosine"

    def supported_spaces(self) -> list[str]:
        return ["cosine", "l2", "ip"]

    def _bucket(self, token: str) -> int:
        return int(hashlib.md5(token.encode("utf-8")).hexdigest()[:4], 16) % self.dim

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in input]

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _tokens(text)
        for i, tok in enumerate(tokens):
            vec[self._bucket(tok)] += 1.0
            if i + 1 < len(tokens):
                vec[self._bucket(f"{tok}~{tokens[i + 1]}")] += 0.5
        norm = sum(v * v for v in vec) ** 0.5
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec


def _sentence_transformer_ef(model_name: str):  # type: ignore[no-untyped-def]
    from chromadb.utils.embedding_functions import (
        SentenceTransformerEmbeddingFunction,
    )

    return SentenceTransformerEmbeddingFunction(model_name=model_name)


class VectorStore:
    """Persistent ChromaDB store synced idempotently from document chunks."""

    def __init__(self, settings: Settings, embed_fn: object | None = None) -> None:
        self.settings = settings
        persist_dir = settings.resolved_chroma_dir()
        persist_dir.mkdir(parents=True, exist_ok=True)
        self._fingerprint_path = persist_dir / "corpus_fingerprint.json"
        if embed_fn is not None:
            embedding_function = embed_fn
        elif settings.execution_mode == ExecutionMode.MOCK:
            embedding_function = DeterministicEmbeddingFunction()
        else:
            embedding_function = _sentence_transformer_ef(settings.embedding_model)
        import chromadb

        self._client = chromadb.PersistentClient(path=str(persist_dir))
        try:
            self.collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
                embedding_function=embedding_function,  # type: ignore[arg-type]
            )
        except Exception:
            # A collection persisted under a different embedding function
            # (e.g. MOCK deterministic vs LIVE sentence-transformer on the
            # same directory) cannot be reused. The document corpus on disk
            # is the source of truth and sync_corpus() rebuilds the index,
            # so recreating the collection is safe here.
            try:
                self._client.delete_collection(COLLECTION_NAME)
            except Exception:
                pass
            self.collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
                embedding_function=embedding_function,  # type: ignore[arg-type]
            )

    def count(self) -> int:
        return int(self.collection.count())

    def list_ids(self) -> list[str]:
        got = self.collection.get(include=[])
        return list(got.get("ids") or [])

    def _stored_fingerprint(self) -> str | None:
        try:
            data = json.loads(self._fingerprint_path.read_text(encoding="utf-8"))
            value = data.get("fingerprint")
            return value if isinstance(value, str) else None
        except (OSError, ValueError):
            return None

    def _write_fingerprint(self, fingerprint: str, chunk_ids: list[str]) -> None:
        payload = {
            "fingerprint": fingerprint,
            "count": len(chunk_ids),
            "chunk_ids": sorted(chunk_ids),
        }
        tmp = self._fingerprint_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(tmp, self._fingerprint_path)

    def sync_corpus(self, chunks: Sequence[DocumentChunk]) -> dict[str, object]:
        desired = {c.chunk_id: c for c in chunks}
        fingerprint = corpus_fingerprint(chunks)
        current_ids = set(self.list_ids())
        if self._stored_fingerprint() == fingerprint and current_ids == set(desired):
            return {
                "added": 0,
                "removed": 0,
                "updated": 0,
                "unchanged": len(desired),
                "total": len(desired),
                "fingerprint": fingerprint,
            }
        existing_docs: dict[str, str] = {}
        overlap_ids = sorted(current_ids & set(desired))
        if overlap_ids:
            got = self.collection.get(ids=overlap_ids, include=["documents"])
            for cid, doc in zip(got.get("ids") or [], got.get("documents") or []):
                existing_docs[str(cid)] = str(doc or "")
        to_upsert: list[DocumentChunk] = []
        added = 0
        updated = 0
        for cid in sorted(desired):
            chunk = desired[cid]
            if cid not in existing_docs:
                to_upsert.append(chunk)
                added += 1
            elif existing_docs[cid] != chunk.content:
                to_upsert.append(chunk)
                updated += 1
        removed = sorted(current_ids - set(desired))
        if removed:
            self.collection.delete(ids=removed)
        if to_upsert:
            self.collection.upsert(
                ids=[c.chunk_id for c in to_upsert],
                documents=[c.content for c in to_upsert],
                metadatas=[dict(c.metadata) for c in to_upsert],
            )
        self._write_fingerprint(fingerprint, list(desired.keys()))
        return {
            "added": added,
            "removed": len(removed),
            "updated": updated,
            "unchanged": len(desired) - len(to_upsert),
            "total": len(desired),
            "fingerprint": fingerprint,
        }

    def search(self, query: str, k: int = 20) -> list[Stage1Candidate]:
        """Top-k cosine search. distance = 1 - similarity (0 = identical)."""
        total = self.count()
        if total == 0:
            return []
        n = min(k, total)
        result = self.collection.query(
            query_texts=[query],
            n_results=n,
            include=["documents", "metadatas", "distances"],
        )
        ids = (result.get("ids") or [[]])[0]
        docs = (result.get("documents") or [[]])[0]
        metas = (result.get("metadatas") or [[]])[0]
        dists = (result.get("distances") or [[]])[0]
        out: list[Stage1Candidate] = []
        for i, cid in enumerate(ids):
            distance = float(dists[i]) if i < len(dists) else 0.0
            meta = metas[i] if i < len(metas) and isinstance(metas[i], dict) else {}
            out.append(
                Stage1Candidate(
                    rank=i + 1,
                    chunk_id=str(cid),
                    source=str(meta.get("source", "")),
                    content=str(docs[i] if i < len(docs) else ""),
                    distance=distance,
                    similarity=max(-1.0, min(1.0, 1.0 - distance)),
                )
            )
        return out


def build_vector_store(
    settings: Settings, embed_fn: object | None = None
) -> VectorStore:
    return VectorStore(settings, embed_fn=embed_fn)
