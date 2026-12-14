import numpy as np
import pytest

from src.chunking import SourceDocument, StructureAwareChunker
from src.indexer import Encoder
from src.search import BM25Search, DenseSearch, ranked, tokenize


def pieces(*texts):
    chunker = StructureAwareChunker()
    return [chunker.chunk(SourceDocument(f"doc-{i}.md", text))[0] for i, text in enumerate(texts)]


@pytest.fixture(scope="module")
def mini_lm():
    return Encoder()


def test_rare_identifier_is_first_and_tokenization_is_symmetric():
    target, first, second, third = pieces(
        "Set endpointslice.kubernetes.io/managed-by for parallel controllers.",
        "The cluster controller reads the kubernetes API.",
        "The transport service discovers clients.",
        "Other node agents report resource pressure.",
    )
    search = BM25Search([target, first, second, third])
    results = search.search("ENDPOINTSLICE.KUBERNETES.IO/MANAGED-BY?", 3)
    assert results[0].rank == 1 and results[0].chunk == target
    assert tokenize("`spec.backoffLimitPerIndex`") == ["spec.backofflimitperindex"]
    assert search.search("nomatches", 3) == []


def test_actual_model_semantic_paraphrase_and_cosine_direction(tmp_path, mini_lm):
    target, other, last = pieces(
        "An automobile consumes gasoline, powering the engine.",
        "Astronomers study stars and distant galaxies with telescopes.",
        "Bakers mix flour, water and yeast before baking bread.",
    )
    query = "A car needs fuel to run its motor."
    assert set(tokenize(query)).isdisjoint(tokenize(target.content))
    search = DenseSearch([other, last, target], mini_lm, tmp_path)
    results = search.search(query, 3)
    assert [result.rank for result in results] == [1, 2, 3]
    assert results[0].chunk == target
    assert results[0].score > results[1].score > results[2].score
    stored = search.index.get(include=["embeddings"])
    assert np.allclose(np.linalg.norm(stored["embeddings"], axis=1), 1)
    vector = mini_lm.encode([query])[0]
    assert np.isclose(np.linalg.norm(vector), 1)
    expected = dict(zip(stored["ids"], stored["embeddings"] @ vector))
    for result in results:
        assert result.score == pytest.approx(expected[result.chunk.id], abs=1e-5)
    assert DenseSearch([other, last, target], mini_lm, tmp_path).index.count() == 3


def test_long_input_preserves_suffix_and_uses_same_short_embedding(mini_lm):
    prefix = "apple " * (mini_lm.model.max_seq_length + 10)
    texts = [prefix + "particle physics", prefix + "banana cultivation"]
    vectors = mini_lm.encode(texts)
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1)
    assert not np.allclose(vectors[0], vectors[1])
    short = ["A car needs fuel."]
    original = mini_lm.model.encode(short, normalize_embeddings=True)
    assert np.allclose(mini_lm.encode(short), original, atol=1e-6)


def test_deterministic_ties_at_cutoff(tmp_path, mini_lm):
    chunks = pieces("equal wording", "equal wording", "equal wording")
    expected = min(chunks, key=lambda chunk: chunk.id)
    assert ranked([(chunk, 0.0) for chunk in reversed(chunks)], 1)[0].chunk == expected
    assert BM25Search(chunks).search("equal", 1)[0].chunk == expected
    assert DenseSearch(chunks, mini_lm, tmp_path).search("equal", 1)[0].chunk == expected
