"""Metadata-filtered semantic retrieval with an offline TF-IDF fallback."""
import json
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


@lru_cache(maxsize=2)
def _embedding_model(name: str):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


class KnowledgeBase:
    def __init__(self, path="knowledge_base/documents.json", embedding_model="all-MiniLM-L6-v2"):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.disclaimer = data.get("disclaimer", "")
        self.documents = data["documents"]
        self.embedding_model = embedding_model
        self._texts = [f"{d['title']}. {d['text']}" for d in self.documents]
        self._vectorizer = TfidfVectorizer(stop_words="english")
        self._matrix = self._vectorizer.fit_transform(self._texts)
        self._dense_model = None
        self._dense_matrix = None

    def retrieve(self, query: str, top_k: int = 3, doc_type: str | None = None, min_score: float = 0.0) -> list[dict]:
        """Retrieve by cosine similarity; doc_type filtering is strict and happens first."""
        candidates = [(i, d) for i, d in enumerate(self.documents) if doc_type is None or d.get("type") == doc_type]
        if not candidates or top_k <= 0:
            return []
        scores = None
        try:
            if self._dense_model is None:
                self._dense_model = _embedding_model(self.embedding_model)
                self._dense_matrix = self._dense_model.encode(self._texts, normalize_embeddings=True)
            q = self._dense_model.encode([query], normalize_embeddings=True)[0]
            scores = self._dense_matrix @ q
        except Exception:
            q = self._vectorizer.transform([query])
            scores = cosine_similarity(q, self._matrix)[0]
        ranked = sorted(((d, float(scores[i])) for i, d in candidates), key=lambda x: x[1], reverse=True)
        return [{**d, "relevance_score": round(score, 4)} for d, score in ranked if score >= min_score][:top_k]
