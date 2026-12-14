"""Load exclusively the versioned, hash-checked source files in the corpus manifest."""
from hashlib import sha256
import json
from pathlib import Path

from src.chunking import SourceDocument


def load_documents(data: Path) -> list[SourceDocument]:
    manifest = json.loads((data / "corpus_manifest.json").read_text())
    documents = []
    for entry in manifest["documents"]:
        path = (data / entry["path"]).resolve()
        if not path.is_relative_to((data / "corpus").resolve()):
            raise ValueError(f"Corpus file outside the corpus directory: {entry['path']}")
        if sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Corpus digest mismatch: {entry['path']}")
        documents.append(SourceDocument.from_path(path, id=entry["id"], url=entry["url"],
                                                   source_url=entry["source_url"]))
    return documents
