import asyncio
from time import perf_counter

import numpy as np


def load_model(settings):
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(settings.embedding_threads)
    model = SentenceTransformer(
        settings.embedding_model, revision=settings.embedding_revision, device="cpu",
        model_kwargs={"use_safetensors": True},
    )
    model.encode("How do I access the staging Kubernetes cluster?", normalize_embeddings=True)
    return model


class Embedder:
    def __init__(self, model):
        self.model = model
        self.dimension = model.get_sentence_embedding_dimension()
        self.slot = asyncio.Semaphore(1)

    async def generate(self, text, trace):
        with trace.span("embedding.generate", "EMBEDDING") as span:
            started = perf_counter()
            async with self.slot:
                vector = await asyncio.to_thread(
                    self.model.encode, text, normalize_embeddings=True, show_progress_bar=False,
                )
            latency = (perf_counter() - started) * 1000
            span.set_attribute("embedding.latency_ms", latency)
            return np.asarray(vector, dtype="<f4").tobytes(), latency
