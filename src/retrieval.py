"""
Lightweight retrieval over the knowledge base — the "vector database for
semantic retrieval" from step 18, implemented here with TF-IDF + cosine
similarity so it needs no downloaded embedding model and no external
service, which keeps the prototype runnable offline.

Swapping this for a real embedding-based vector store (e.g. sentence
embeddings + Chroma/FAISS/Pinecone) later is a drop-in replacement: nothing
outside this file needs to change, since agents only ever call
`KnowledgeBase.retrieve(query, ...)`.
"""
import json

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class KnowledgeBase:
    def __init__(self, path: str = "knowledge_base/documents.json"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        self.disclaimer = data.get("disclaimer", "")
        self.documents = data["documents"]
        self._texts = [f"{d['title']}. {d['text']}" for d in self.documents]
        self._vectorizer = TfidfVectorizer(stop_words="english")
        self._matrix = self._vectorizer.fit_transform(self._texts)

    def retrieve(self, query: str, top_k: int = 3, doc_type: str | None = None, min_score: float = 0.05) -> list[dict]:
        """Return up to top_k documents most relevant to `query`, optionally
        filtered to a single `doc_type` (e.g. "standard" or "sdlc_guidance").
        Documents scoring below min_score are dropped rather than padding
        the result with irrelevant matches."""
        query_vec = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self._matrix)[0]

        ranked = sorted(zip(self.documents, scores), key=lambda pair: pair[1], reverse=True)

        results = []
        for doc, score in ranked:
            if doc_type and doc["type"] != doc_type:
                continue
            if score < min_score:
                continue
            results.append({**doc, "relevance_score": round(float(score), 3)})
            if len(results) >= top_k:
                break
        return results
