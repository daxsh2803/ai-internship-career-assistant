from collections import OrderedDict
import hashlib
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

try:
    import opentelemetry.util.types as otel_types
    otel_types._ExtendedAttributes = getattr(otel_types, "Attributes", None)
    import opentelemetry.attributes as otel_attrs
    otel_attrs._VALID_ANY_VALUE_TYPES = (bool, str, bytes, int, float)
except Exception:
    pass

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
except Exception:
    chromadb = None
    ChromaSettings = None

from app.core.config import settings
from app.services.chunking_service import JobChunk

class LocalEmbeddingService:
    _instance: Optional["LocalEmbeddingService"] = None
    _model = None
    _reranker = None
    _chroma_client = None
    HNSW_INDEX_CONFIG: Dict[str, Any] = {
        "hnsw:space": "cosine",
        "hnsw:construction_ef": 128,
        "hnsw:search_ef": 64,
        "hnsw:M": 16,
    }

    def __init__(self, embedding_cache_size: int = 512):
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dim = settings.EMBEDDING_DIM
        self.reranker_model_name = "cross-encoder/ms-marco-MiniLM-L-6-v2"
        self.vectorstore_path = Path("./data/vectorstore")
        self._embedding_cache_size = max(64, embedding_cache_size)
        self._embedding_cache: "OrderedDict[str, List[float]]" = OrderedDict()
        self._collection_cache: Dict[str, Any] = {}
        self.cache_hits = 0
        self.cache_misses = 0

    @classmethod
    def get_instance(cls) -> "LocalEmbeddingService":
        if cls._instance is None:
            cls._instance = LocalEmbeddingService()
        return cls._instance

    def warmup(self) -> None:
        """Pre-load embedding and cross-encoder singletons so first request avoids cold start."""
        self._load_model()
        self._load_reranker()

    def get_index_config(self) -> Dict[str, Any]:
        return dict(self.HNSW_INDEX_CONFIG)

    def _load_model(self):
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name, device="cpu")
            return
        except Exception:
            pass

        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device="cpu")
            return
        except Exception:
            self._model = None

    def _load_reranker(self):
        if self._reranker is not None:
            return
        try:
            from sentence_transformers import CrossEncoder
            self._reranker = CrossEncoder(self.reranker_model_name, device="cpu")
        except Exception:
            self._reranker = None

    def get_embedding(self, text: str) -> List[float]:
        if not text or not text.strip():
            return [0.0] * self.dim
        cleaned = text.strip()
        cached = self._embedding_cache.get(cleaned)
        if cached is not None:
            self.cache_hits += 1
            self._embedding_cache.move_to_end(cleaned)
            return cached

        self.cache_misses += 1
        self._load_model()
        vec_list: Optional[List[float]] = None
        if self._model is not None:
            try:
                vec = self._model.encode(cleaned, normalize_embeddings=True)
                vec_list = vec.tolist() if hasattr(vec, "tolist") else [float(x) for x in vec]
            except Exception:
                vec_list = None
        if vec_list is None:
            vec_list = self._generate_fallback_vector(cleaned)

        self._embedding_cache[cleaned] = vec_list
        if len(self._embedding_cache) > self._embedding_cache_size:
            self._embedding_cache.popitem(last=False)
        return vec_list

    def clear_embedding_cache(self) -> None:
        self._embedding_cache.clear()
        self.cache_hits = 0
        self.cache_misses = 0

    def get_embeddings(self, texts: List[str], batch_size: int = 64) -> List[List[float]]:
        cleaned = [t.strip() if t and t.strip() else "" for t in texts]
        if not cleaned:
            return []
        self._load_model()
        if self._model is not None:
            try:
                vectors = self._model.encode(
                    cleaned,
                    batch_size=batch_size,
                    normalize_embeddings=True,
                    show_progress_bar=False,
                )
                return [[float(val) for val in row] for row in vectors]
            except Exception:
                pass
        return [self._generate_fallback_vector(t) for t in cleaned]

    def rerank(self, query: str, candidate_texts: List[str], batch_size: int = 32) -> List[float]:
        if not candidate_texts:
            return []
        self._load_reranker()
        if self._reranker is not None:
            try:
                pairs = [[query, text] for text in candidate_texts]
                scores = self._reranker.predict(pairs, batch_size=batch_size, show_progress_bar=False)
                return [float(s) for s in scores]
            except Exception:
                pass

        query_emb = self.get_embedding(query)
        cand_embs = self.get_embeddings(candidate_texts)
        return [self.cosine_similarity(query_emb, ce) for ce in cand_embs]

    def _generate_fallback_vector(self, text: str) -> List[float]:
        tokens = text.lower().split()
        vec = np.zeros(self.dim, dtype=np.float32)
        for token in tokens:
            h = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            val = ((h >> 8) % 1000) / 1000.0 - 0.5
            vec[idx] += val
        norm = np.linalg.norm(vec)
        if norm > 1e-6:
            vec = vec / norm
        else:
            vec[0] = 1.0
        return [float(x) for x in vec]

    @staticmethod
    def cosine_similarity(v1: List[float], v2: List[float]) -> float:
        if len(v1) != len(v2) or not v1:
            return 0.0
        a = np.asarray(v1, dtype=np.float32)
        b = np.asarray(v2, dtype=np.float32)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom < 1e-6:
            return 0.0
        return float(np.dot(a, b) / denom)

    def get_chroma_client(self, persist_dir: Optional[str] = None):
        target_dir = Path(persist_dir) if persist_dir else self.vectorstore_path
        target_dir.mkdir(parents=True, exist_ok=True)
        if self._chroma_client is None:
            if chromadb is None:
                raise RuntimeError("ChromaDB is not installed or available.")
            self._chroma_client = chromadb.PersistentClient(path=str(target_dir))
        return self._chroma_client

    def get_collection(self, collection_name: str = "internship_chunks", persist_dir: Optional[str] = None):
        target_dir = str(Path(persist_dir).resolve()) if persist_dir else str(self.vectorstore_path.resolve())
        cache_key = f"{target_dir}::{collection_name}"
        if cache_key in self._collection_cache:
            return self._collection_cache[cache_key]
        client = self.get_chroma_client(persist_dir)
        collection = client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self._collection_cache[cache_key] = collection
        return collection

    def index_chunks(
        self,
        chunks: List[JobChunk],
        collection_name: str = "internship_chunks",
        persist_dir: Optional[str] = None,
        batch_size: int = 64,
    ) -> int:
        if not chunks:
            return 0
        collection = self.get_collection(collection_name, persist_dir)
        total_chunks = len(chunks)

        for i in range(0, total_chunks, batch_size):
            batch = chunks[i : i + batch_size]
            ids = [c.chunk_id for c in batch]
            docs = [c.content for c in batch]
            embs = self.get_embeddings(docs, batch_size=batch_size)
            metas = []
            for c in batch:
                clean_meta: Dict[str, Any] = {}
                for k, v in c.metadata.items():
                    if isinstance(v, (str, int, float, bool)):
                        clean_meta[k] = v
                    elif v is None:
                        clean_meta[k] = ""
                    else:
                        clean_meta[k] = str(v)
                metas.append(clean_meta)

            collection.upsert(
                ids=ids,
                embeddings=embs,
                documents=docs,
                metadatas=metas,
            )

        return total_chunks
