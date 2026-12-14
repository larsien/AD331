"""Comparable result models and retrieval over a shared chunk set."""
from functools import lru_cache
import os
from pathlib import Path
import re

from pydantic import BaseModel, Field
from rank_bm25 import BM25Okapi

from src.chunking import DocumentChunk, FixedSizeChunker, SourceDocument, StructureAwareChunker
from src.indexer import Encoder, open_dense
from src.corpus import load_documents

ROOT = Path(__file__).resolve().parents[1]
CONFIGURATIONS = ("256", "512", "1024", "Structure-Aware")
TERM = re.compile(r"[\w]+(?:[./:-][\w]+)*", re.UNICODE)


class SearchResult(BaseModel):
    rank: int = Field(gt=0)
    score: float
    chunk: DocumentChunk


def tokenize(text: str) -> list[str]:
    return [match.group().casefold() for match in TERM.finditer(text)]


def ranked(scored: list[tuple[DocumentChunk, float]], k: int) -> list[SearchResult]:
    return [SearchResult(rank=rank, score=score, chunk=chunk)
            for rank, (chunk, score) in enumerate(
                sorted(scored, key=lambda item: (-item[1], item[0].id))[:k], 1)]


class BM25Search:
    def __init__(self, chunks: list[DocumentChunk]) -> None:
        self.chunks = chunks
        tokenized = [tokenize(chunk.content) for chunk in chunks]
        self.index = BM25Okapi(tokenized) if any(tokenized) else None

    def search(self, query: str, k: int) -> list[SearchResult]:
        terms = tokenize(query)
        if not self.index or not terms or k < 1:
            return []
        scores = self.index.get_scores(terms)
        terms = set(terms)
        return ranked([(chunk, float(score)) for chunk, score, frequencies in
                       zip(self.chunks, scores, self.index.doc_freqs)
                       if not terms.isdisjoint(frequencies)], k)


class DenseSearch:
    def __init__(self, chunks: list[DocumentChunk], encoder: Encoder, cache: Path) -> None:
        self.chunks = {chunk.id: chunk for chunk in chunks}
        self.encoder = encoder
        self.index = open_dense(chunks, encoder, cache)

    def search(self, query: str, k: int) -> list[SearchResult]:
        if not self.chunks or not query.strip() or k < 1:
            return []
        matches = self.index.query(query_embeddings=self.encoder.encode([query]).tolist(),
                                   n_results=len(self.chunks), include=["distances"])
        return ranked([(self.chunks[id], 1.0 - distance)
                       for id, distance in zip(matches["ids"][0], matches["distances"][0])], k)


@lru_cache(maxsize=4)
def chunks_for(config: str) -> list[DocumentChunk]:
    if config not in CONFIGURATIONS:
        raise ValueError(f"Unknown chunking configuration: {config}")
    chunker = StructureAwareChunker() if config == "Structure-Aware" else FixedSizeChunker(int(config), 32)
    return [chunk for doc in load_documents(ROOT / "data") for chunk in chunker.chunk(doc)]


@lru_cache(maxsize=1)
def encoder() -> Encoder:
    return Encoder()


@lru_cache(maxsize=8)
def searcher(method: str, config: str):
    chunks = chunks_for(config)
    if method == "BM25":
        return BM25Search(chunks)
    if method != "Dense":
        raise ValueError(f"Unknown retrieval method: {method}")
    return DenseSearch(chunks, encoder(), Path(os.getenv("SEARCH_CACHE", ROOT / ".cache/chroma")))
