"""Duplicate control for generated questions (thesis Section 3.6.1.1, Table 11).

The rubric specifies cosine similarity between sentence embeddings of a candidate question and every item of
the live bank [75]: 0.85 or above is rejected, 0.75-0.84 goes to manual review, below 0.75 passes.

Backend: Sentence-BERT (all-MiniLM-L6-v2, run locally on the CPU, so no question text leaves the platform).
When sentence-transformers is not installed, or SIMILARITY_BACKEND=lexical, the earlier word-frequency cosine is
used with the same thresholds, so the service always starts. The backend in use is reported with every result.

Bank embeddings are computed once and cached in data/cache (keyed by the model and the content of banks.json).
"""
import hashlib
import json
import math
import os
import re
import threading
from collections import Counter

REJECT_SIM, REVIEW_SIM = 0.85, 0.75
MODEL_NAME = os.getenv("SIMILARITY_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
WANTED = os.getenv("SIMILARITY_BACKEND", "sbert").lower()
CACHE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "cache")

STOP = set("a an the of to in on for and or is are do does did you your i me my we our it its this that these "
           "those be been was were what which who how why when where would could should can will with about as at "
           "by from have has had there their they them than then so if not any some more most".split())


def _vec(text):
    return Counter(w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP)


def _lex_cos(a, b):
    num = sum(a[k] * b[k] for k in a if k in b)
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


class Similarity:
    def __init__(self, bank_texts):
        """bank_texts: {part: [text, ...]} from the research-derived banks."""
        self.bank_texts = bank_texts
        self.backend = "lexical"
        self._model = None
        self._bank_emb = {}
        self._lock = threading.Lock()
        self._lex = {p: [_vec(t) for t in texts] for p, texts in bank_texts.items()}
        self._ready = threading.Event()
        if WANTED == "sbert":
            threading.Thread(target=self._load, daemon=True).start()  # warm up without delaying service start
        else:
            self._ready.set()

    # --- loading ---------------------------------------------------------------------------------------------
    def _cache_path(self):
        digest = hashlib.sha1(json.dumps(self.bank_texts, sort_keys=True).encode("utf-8")).hexdigest()[:12]
        safe = re.sub(r"[^a-zA-Z0-9]+", "_", MODEL_NAME)
        return os.path.join(CACHE_DIR, f"bank_emb_{safe}_{digest}.npz")

    def _load(self):
        try:
            import numpy as np
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(MODEL_NAME, device="cpu")
            path = self._cache_path()
            emb = {}
            if os.path.exists(path):
                data = np.load(path)
                emb = {p: data[p] for p in data.files}
            if set(emb) != set(self.bank_texts):
                emb = {p: model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
                       for p, texts in self.bank_texts.items()}
                os.makedirs(CACHE_DIR, exist_ok=True)
                np.savez_compressed(path, **emb)
            with self._lock:
                self._model, self._bank_emb, self.backend = model, emb, "sbert"
        except Exception as e:  # missing package, no model download, ...: keep the lexical backend
            print(f"[similarity] Sentence-BERT unavailable ({type(e).__name__}: {e}); using word-frequency cosine")
        finally:
            self._ready.set()

    def wait(self, timeout=None):
        """Blocks until the embedding backend has loaded (or failed); used by tools and tests."""
        return self._ready.wait(timeout)

    # --- queries ---------------------------------------------------------------------------------------------
    def encode(self, texts):
        with self._lock:
            model = self._model
        if model is None:
            return None
        return model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    def max_bank_similarity(self, part, texts):
        """Highest similarity of any of the texts to any bank item of the part, the nearest item, the backend."""
        texts = [t for t in texts if t and t.strip()]
        if not texts:
            return 0.0, None, self.backend
        emb = self.encode(texts)
        bank = self._bank_emb.get(part) if emb is not None else None
        if emb is not None and bank is not None and len(bank):
            sims = emb @ bank.T  # embeddings are normalised, so the dot product is the cosine
            i, j = divmod(int(sims.argmax()), sims.shape[1])
            return round(float(sims[i, j]), 3), self.bank_texts[part][j], "sbert"
        best, nearest = 0.0, None
        for t in texts:
            v = _vec(t)
            for k, b in enumerate(self._lex[part]):
                s = _lex_cos(v, b)
                if s > best:
                    best, nearest = s, self.bank_texts[part][k]
        return round(best, 3), nearest, "lexical"

    def bank_alignment(self, part, texts, k=5):
        """How much the task resembles the bank's style for the part: for each text, the mean similarity to its
        k nearest bank items, averaged. Unlike the maximum, one near-copy does not dominate it."""
        texts = [t for t in texts if t and t.strip()]
        if not texts:
            return 0.0
        emb = self.encode(texts)
        bank = self._bank_emb.get(part) if emb is not None else None
        if emb is not None and bank is not None and len(bank):
            import numpy as np
            sims = emb @ bank.T
            top = np.sort(sims, axis=1)[:, -k:]
            return round(float(top.mean()), 3)
        per_text = []
        for t in texts:
            v = _vec(t)
            sims = sorted((_lex_cos(v, b) for b in self._lex[part]), reverse=True)[:k]
            per_text.append(sum(sims) / len(sims) if sims else 0.0)
        return round(sum(per_text) / len(per_text), 3)

    def max_similarity_to(self, texts, others):
        """Highest similarity between any of texts and any of others (e.g. the learner's earlier questions)."""
        texts = [t for t in texts if t and t.strip()]
        others = [o for o in others if o and o.strip()]
        if not texts or not others:
            return 0.0
        a, b = self.encode(texts), self.encode(others)
        if a is not None and b is not None:
            return round(float((a @ b.T).max()), 3)
        return round(max(_lex_cos(_vec(x), _vec(y)) for x in texts for y in others), 3)

    def rank(self, query, candidates, top=10):
        """Indices of the candidates most similar to the query (used to link Part 3 bank items to Part 2)."""
        if not query or not candidates:
            return list(range(min(top, len(candidates))))
        q, c = self.encode([query]), self.encode(candidates)
        if q is not None and c is not None:
            scores = (c @ q.T).ravel().tolist()
        else:
            v = _vec(query)
            scores = [_lex_cos(v, _vec(x)) for x in candidates]
        return sorted(range(len(candidates)), key=lambda i: -scores[i])[:top]
