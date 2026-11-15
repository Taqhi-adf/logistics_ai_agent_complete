"""Small, transparent retrieval component.

Default mode uses lexical overlap so the app works offline and installs quickly.
For production, replace this with an approved, evaluated vector/hybrid retriever.
"""
from pathlib import Path
import re

KB_DIR = Path(__file__).resolve().parent.parent / "knowledge_base"


def load_documents() -> list[str]:
    documents = []
    for path in sorted(KB_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        for chunk in re.split(r"\n## ", text):
            chunk = chunk.strip()
            if chunk:
                documents.append(chunk)
    return documents


class ColdChainRetriever:
    def __init__(self):
        self.documents = load_documents()

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9°.-]+", text.lower()))

    def retrieve(self, query: str, k: int = 3) -> list[str]:
        query_tokens = self._tokens(query)
        scored = []
        for doc in self.documents:
            doc_tokens = self._tokens(doc)
            overlap = len(query_tokens & doc_tokens)
            # Tiny tie-breaker: terms that appear in a shorter document are more specific.
            score = overlap / max(len(doc_tokens) ** 0.5, 1)
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored[:k]]


retriever = ColdChainRetriever()
