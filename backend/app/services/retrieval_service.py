from collections import OrderedDict
import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.schemas.job import (
    MatchedChunkInfo,
    SemanticSearchRequest,
    SemanticSearchResponse,
    SemanticSearchResultItem,
    StandardJobPosting,
)
from app.services.chunking_service import ChunkingService, JobChunk
from app.services.dataset_loader import DatasetLoaderService
from app.services.embedding_service import LocalEmbeddingService

class BM25Retriever:
    def __init__(self, corpus: List[str], chunk_ids: List[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.chunk_ids = chunk_ids
        self.corpus_size = len(corpus)
        self.tokenized_corpus = [self._tokenize(doc) for doc in corpus]
        self.doc_lens = [len(doc) for doc in self.tokenized_corpus]
        self.avg_doc_len = sum(self.doc_lens) / max(1, self.corpus_size)

        self.doc_freqs: Dict[str, int] = {}
        self.doc_term_counts: List[Dict[str, int]] = []
        self.postings: Dict[str, List[Tuple[int, int]]] = {}

        for doc_idx, doc in enumerate(self.tokenized_corpus):
            term_counts: Dict[str, int] = {}
            for term in doc:
                term_counts[term] = term_counts.get(term, 0) + 1
            self.doc_term_counts.append(term_counts)
            for term, tf in term_counts.items():
                self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1
                self.postings.setdefault(term, []).append((doc_idx, tf))

        self.idf: Dict[str, float] = {}
        for term, freq in self.doc_freqs.items():
            self.idf[term] = math.log(1.0 + (self.corpus_size - freq + 0.5) / (freq + 0.5))

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        cleaned = re.sub(r"[^\w\+\#\.]+", " ", text.lower())
        tokens = [t for t in cleaned.split() if len(t) > 1 or t in {"c", "r"}]
        return tokens

    def search(self, query: str, top_n: int = 50) -> List[Tuple[str, float]]:
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        doc_scores: Dict[int, float] = {}
        avg_len = max(1.0, self.avg_doc_len)
        for q in query_tokens:
            idf_val = self.idf.get(q)
            if idf_val is None:
                continue
            for doc_idx, tf in self.postings.get(q, ()):
                doc_len = self.doc_lens[doc_idx]
                denom = tf + self.k1 * (1.0 - self.b + self.b * (doc_len / avg_len))
                doc_scores[doc_idx] = doc_scores.get(doc_idx, 0.0) + (
                    idf_val * (tf * (self.k1 + 1.0)) / denom
                )

        if not doc_scores:
            return []

        ranked = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)[:top_n]
        return [(self.chunk_ids[doc_idx], score) for doc_idx, score in ranked]

class HybridRetrievalService:
    _instance: Optional["HybridRetrievalService"] = None
    DENSE_WEIGHT: float = 0.55
    SPARSE_WEIGHT: float = 0.45
    RRF_K: int = 60

    def __init__(
        self,
        data_file: Optional[str] = None,
        vectorstore_dir: Optional[str] = None,
        cache_maxsize: int = 256,
    ):
        self.data_loader = DatasetLoaderService.get_instance(data_file)
        self.embedding_service = LocalEmbeddingService.get_instance()
        self.vectorstore_dir = vectorstore_dir or "data/vectorstore"

        self.jobs: Dict[str, StandardJobPosting] = {j.id: j for j in self.data_loader.get_all_postings()}
        self.all_chunks: List[JobChunk] = ChunkingService.chunk_all_jobs(list(self.jobs.values()))
        self.chunk_lookup: Dict[str, JobChunk] = {c.chunk_id: c for c in self.all_chunks}

        corpus = [c.content for c in self.all_chunks]
        chunk_ids = [c.chunk_id for c in self.all_chunks]
        self.bm25 = BM25Retriever(corpus=corpus, chunk_ids=chunk_ids)

        self._cache_maxsize = max(32, cache_maxsize)
        self._result_cache: "OrderedDict[Tuple[Any, ...], SemanticSearchResponse]" = OrderedDict()
        self.cache_hits = 0
        self.cache_misses = 0

    @classmethod
    def get_instance(cls, data_file: Optional[str] = None, vectorstore_dir: Optional[str] = None) -> "HybridRetrievalService":
        if cls._instance is None:
            cls._instance = cls(data_file, vectorstore_dir)
        return cls._instance

    def clear_cache(self) -> None:
        self._result_cache.clear()
        self.cache_hits = 0
        self.cache_misses = 0

    def get_cache_stats(self) -> Dict[str, Any]:
        total = self.cache_hits + self.cache_misses
        return {
            "entries": len(self._result_cache),
            "maxsize": self._cache_maxsize,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "hit_rate": round(self.cache_hits / total, 4) if total else 0.0,
        }

    def search(
        self,
        query: str,
        domain: Optional[str] = None,
        is_remote: Optional[bool] = None,
        top_k: int = 5,
        use_reranker: bool = True,
    ) -> SemanticSearchResponse:
        if not query or not query.strip():
            return SemanticSearchResponse(total_matches=0, query=query, results=[])

        norm_query = " ".join(query.strip().split())
        cache_key = (
            norm_query.lower(),
            domain.strip().lower() if domain else None,
            is_remote,
            top_k,
            bool(use_reranker),
        )
        cached = self._result_cache.get(cache_key)
        if cached is not None:
            self.cache_hits += 1
            self._result_cache.move_to_end(cache_key)
            return cached.model_copy(deep=False)

        self.cache_misses += 1
        dense_top_n = 45 if top_k <= 10 else 60
        sparse_top_n = 45 if top_k <= 10 else 60
        dense_ranked_chunks = self._dense_search(norm_query, top_n=dense_top_n)
        sparse_ranked_chunks = self._sparse_search(norm_query, top_n=sparse_top_n)

        fused_chunk_scores = self._reciprocal_rank_fusion(
            dense_ranked_chunks,
            sparse_ranked_chunks,
            k=self.RRF_K,
        )

        job_chunks_map: Dict[str, List[Tuple[JobChunk, float]]] = {}
        job_base_scores: Dict[str, float] = {}

        for chunk_id, rrf_score in fused_chunk_scores.items():
            chunk = self.chunk_lookup.get(chunk_id)
            if not chunk:
                continue

            job_id = chunk.job_id
            job = self.jobs.get(job_id)
            if not job:
                continue

            if domain and domain.lower() not in job.domain.lower():
                continue
            if is_remote is not None and job.is_remote != is_remote:
                continue

            if job_id not in job_chunks_map:
                job_chunks_map[job_id] = []
                job_base_scores[job_id] = 0.0

            job_chunks_map[job_id].append((chunk, rrf_score))
            job_base_scores[job_id] += rrf_score

        if not job_chunks_map:
            empty_res = SemanticSearchResponse(total_matches=0, query=query, results=[])
            self._store_cache(cache_key, empty_res)
            return empty_res

        sorted_job_ids = sorted(job_base_scores.keys(), key=lambda jid: job_base_scores[jid], reverse=True)
        rerank_pool = min(12, max(top_k + 4, 8)) if top_k <= 10 else min(25, top_k + 5)
        candidate_job_ids = sorted_job_ids[:rerank_pool]

        if use_reranker and candidate_job_ids:
            ce_scores = self._cross_encoder_rerank(norm_query, candidate_job_ids)
            max_rrf = max((job_base_scores[jid] for jid in candidate_job_ids), default=1.0) or 1.0
            final_job_scores = {}
            for jid in candidate_job_ids:
                ce_prob = ce_scores.get(jid, 0.0)
                if ce_prob < 0.05:
                    # Keep calibrated near-zero probability for out-of-domain queries
                    final_job_scores[jid] = ce_prob
                else:
                    norm_rrf = job_base_scores[jid] / max_rrf
                    final_job_scores[jid] = (0.85 * ce_prob) + (0.15 * norm_rrf)
        else:
            final_job_scores = {jid: job_base_scores[jid] for jid in candidate_job_ids}

        ranked_jobs = sorted(final_job_scores.keys(), key=lambda jid: final_job_scores[jid], reverse=True)

        result_items: List[SemanticSearchResultItem] = []
        for jid in ranked_jobs[:top_k]:
            job = self.jobs[jid]
            matched_chunks_list = []
            for chunk, score in sorted(job_chunks_map[jid], key=lambda x: x[1], reverse=True)[:3]:
                snippet = chunk.content.split("\n")[0:3]
                matched_chunks_list.append(
                    MatchedChunkInfo(
                        chunk_type=chunk.chunk_type,
                        content_snippet=" | ".join(snippet),
                        score=round(score, 4),
                    )
                )

            norm_score = final_job_scores[jid]
            result_items.append(
                SemanticSearchResultItem(
                    job=job,
                    relevance_score=round(norm_score, 4),
                    matched_chunks=matched_chunks_list,
                )
            )

        response = SemanticSearchResponse(
            total_matches=len(result_items),
            query=query,
            results=result_items,
        )
        self._store_cache(cache_key, response)
        return response

    def _store_cache(self, key: Tuple[Any, ...], response: SemanticSearchResponse) -> None:
        self._result_cache[key] = response
        if len(self._result_cache) > self._cache_maxsize:
            self._result_cache.popitem(last=False)

    def _dense_search(self, query: str, top_n: int = 60) -> List[Tuple[str, float]]:
        try:
            collection = self.embedding_service.get_collection("internship_chunks", self.vectorstore_dir)
            query_emb = self.embedding_service.get_embedding(query)
            results = collection.query(
                query_embeddings=[query_emb],
                n_results=min(top_n, collection.count()),
            )

            ids = results.get("ids", [[]])[0]
            distances = results.get("distances", [[]])[0]
            ranked = []
            for cid, dist in zip(ids, distances):
                sim = max(0.0, 1.0 - float(dist)) if dist is not None else 0.5
                ranked.append((cid, sim))
            return ranked
        except Exception:
            query_emb = self.embedding_service.get_embedding(query)
            ranked = []
            for chunk in self.all_chunks:
                chunk_emb = self.embedding_service.get_embedding(chunk.content)
                sim = self.embedding_service.cosine_similarity(query_emb, chunk_emb)
                ranked.append((chunk.chunk_id, sim))
            ranked.sort(key=lambda x: x[1], reverse=True)
            return ranked[:top_n]

    def _sparse_search(self, query: str, top_n: int = 60) -> List[Tuple[str, float]]:
        return self.bm25.search(query, top_n=top_n)

    def _reciprocal_rank_fusion(
        self,
        dense_results: List[Tuple[str, float]],
        sparse_results: List[Tuple[str, float]],
        k: int = 60,
    ) -> Dict[str, float]:
        rrf_scores: Dict[str, float] = {}

        for rank, (chunk_id, _) in enumerate(dense_results, start=1):
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (self.DENSE_WEIGHT / (k + rank))

        for rank, (chunk_id, _) in enumerate(sparse_results, start=1):
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0.0) + (self.SPARSE_WEIGHT / (k + rank))

        return rrf_scores

    def _cross_encoder_rerank(self, query: str, job_ids: List[str]) -> Dict[str, float]:
        candidate_texts = []
        for jid in job_ids:
            job = self.jobs[jid]
            skills = ", ".join(job.required_skills)
            desc_snippet = (job.job_description or "")[:260].strip()
            text = (
                f"Title: {job.job_title}. Company: {job.company}. Domain: {job.domain}. "
                f"Required Skills: {skills}. Overview: {desc_snippet}"
            )
            candidate_texts.append(text)

        raw_scores = self.embedding_service.rerank(query, candidate_texts)

        final_scores: Dict[str, float] = {}
        for jid, s in zip(job_ids, raw_scores):
            prob = 1.0 / (1.0 + math.exp(-s)) if abs(s) < 30 else (1.0 if s > 0 else 0.0)
            final_scores[jid] = prob

        return final_scores
