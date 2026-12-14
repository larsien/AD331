"""Local MiniLM embeddings and persistent Chroma cosine indexes."""
from hashlib import sha256
from pathlib import Path
from threading import RLock

import chromadb
import numpy as np

from src.chunking import DocumentChunk

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
INDEX_VERSION = "wordpiece-weighted-v1"
INDEX_LOCK = RLock()


class Encoder:
    def __init__(self) -> None:
        import os
        import torch
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(int(os.getenv("OMP_NUM_THREADS", "2")))
        self.model = SentenceTransformer(MODEL, revision=REVISION, device="cpu")
        self.model.eval()
        self.tokenizer = self.model.tokenizer
        self.window_size = self.model.max_seq_length - self.tokenizer.num_special_tokens_to_add()

    def encode(self, texts: list[str]) -> np.ndarray:
        import torch

        vectors = np.zeros((len(texts), self.model.get_sentence_embedding_dimension()), dtype=np.float32)
        windows, owners, weights = [], [], []
        sequences = self.tokenizer(texts, add_special_tokens=False, truncation=False, verbose=False)["input_ids"]
        for owner, ids in enumerate(sequences):
            for start in range(0, max(1, len(ids)), self.window_size):
                window = ids[start:start + self.window_size]
                windows.append({"input_ids": self.tokenizer.build_inputs_with_special_tokens(window)})
                owners.append(owner)
                weights.append(max(1, len(window)))

        with torch.inference_mode():
            for start in range(0, len(windows), 32):
                batch = slice(start, start + 32)
                features = self.tokenizer.pad(windows[batch], padding=True, return_tensors="pt")
                embeddings = self.model(features)["sentence_embedding"]
                unit = torch.nn.functional.normalize(embeddings, dim=1).numpy()
                np.add.at(vectors, owners[batch], unit * np.asarray(weights[batch])[:, None])
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if not np.all(np.isfinite(norms) & (norms > 0)):
            raise ValueError("Encoder returned a non-finite or zero embedding")
        return vectors / norms


def open_dense(chunks: list[DocumentChunk], encoder: Encoder, path: Path):
    identity = sha256(f"{REVISION}:{INDEX_VERSION}:".encode() +
                      "".join(chunk.id for chunk in chunks).encode()).hexdigest()
    with INDEX_LOCK:
        client = chromadb.PersistentClient(path=str(path))
        collection = client.get_or_create_collection(
            name=f"dense-{identity[:48]}", embedding_function=None,
            configuration={"hnsw": {"space": "cosine", "ef_search": max(100, len(chunks)),
                                    "num_threads": 1}},
        )
        present = set(collection.get(include=[])["ids"]) if collection.count() else set()
        missing = [chunk for chunk in chunks if chunk.id not in present]
        for start in range(0, len(missing), 96):
            batch = missing[start:start + 96]
            vectors = encoder.encode([chunk.content for chunk in batch])
            collection.upsert(ids=[chunk.id for chunk in batch], embeddings=vectors.tolist())
    return collection
