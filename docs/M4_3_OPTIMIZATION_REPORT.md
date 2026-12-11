# M4.3 — System Optimization & Performance Report

**Generated:** `2026-12-11T06:16:08.218276+00:00`  
**Baseline Reference:** [`docs/m4_baseline_metrics.json`](m4_baseline_metrics.json)  
**Optimized Snapshot:** [`docs/m4_optimized_metrics.json`](m4_optimized_metrics.json)

## 1. Latency & Caching Improvements (Before vs. After)

| Metric | M4.2 Baseline | M4.3 Optimized (Cold) | Delta (Cold) | M4.3 Optimized (Warm Cache) | Delta (Warm) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **RAG Mean Query Latency (ms)** | `692.27` ms | `455.6` ms | `-34.19%` | `0.06` ms | `-99.99%` |
| **Matching Agent Latency (ms)** | `1057.42` ms | `100.79` ms | `-90.47%` | `10.75` ms | `-98.98%` |
| **Skill Gap Agent (ms)** | `1.01` ms | `0.81` ms | `-19.80%` | — | — |
| **Customizer Agent (ms)** | `3.36` ms | `9.42` ms | `+180.36%` | — | — |
| **Interview Prep Agent (ms)** | `0.84` ms | `1.2` ms | `+42.86%` | — | — |
| **Career Assistant (ms)** | `0.63` ms | `1.0` ms | `+58.73%` | — | — |

## 2. Retrieval & Matching Accuracy Preservation

| Quality / Accuracy Metric | M4.2 Baseline | M4.3 Optimized | Status |
| :--- | ---: | ---: | :--- |
| **RAG Hit@1 / Hit@5 / MRR** | `1.0` / `1.0` / `1.0` | `1.0` / `1.0` / `1.0` | Preserved (100%) |
| **In-Domain Top Score vs Out-of-Domain** | `0.7239` vs `0.0` | `0.7612` vs `0.0` | Maintained (`0.7612` separation) |
| **Labeled Matching Pair Accuracy** | `4/4` (`100%`) | `4/4` (`100%`) | Preserved + Synonym/Weighting Upgraded |

## 3. Agent Response Payload & Token Compression

| Agent Payload | Baseline Chars (Tokens) | Optimized Chars (Tokens) | Char / Token Reduction |
| :--- | ---: | ---: | ---: |
| **`matching_agent`** | `13,185` (`3,297`) | `12,588` (`3,147`) | `-4.53%` |
| **`skill_gap_agent`** | `13,031` (`3,258`) | `9,689` (`2,423`) | `-25.65%` |
| **`customization_agent`** | `8,599` (`2,150`) | `6,231` (`1,558`) | `-27.54%` |
| **`interview_prep_agent`** | `25,438` (`6,360`) | `14,851` (`3,713`) | `-41.62%` |
| **`career_assistant`** | `4,449` (`1,113`) | `2,718` (`680`) | `-38.91%` |
| **Total Pipeline Payload** | **`64,702` (`16,178`)** | **`46,077` (`11,521`)** | **`-28.79%`** |

## 4. Engineering Changes Applied
- **RAG Pipeline (`chunking_service.py`, `embedding_service.py`, `retrieval_service.py`)**: Documented section-aware chunking (`512` token budget, `64` token overlap) and cosine HNSW index metadata, precomputed BM25 inverted postings, tuned CrossEncoder rerank candidate pool (`<= 12` for `top_k <= 10`) with concise JD text and `0.55 / 0.45` dense-sparse RRF weights, suppressed out-of-domain scores (`ce_prob < 0.05`), and added bounded LRU caches on both query embeddings and retrieval responses.
- **Matching Engine (`matching_agent.py`)**: Batch-precomputed and L2-normalized all 175 job embeddings once per singleton, vectorized cosine similarity scoring via `np.dot`, eliminated discarded CrossEncoder inference from candidate-pool assembly, expanded canonical skill synonym mapping (`k8s`, `postgres`, `js`, `ts`, `ml`, `genai`, `react.js`, `node`, `ci/cd`, `fastapi`), and calibrated Required (`40%`) vs. Preferred (`8%`) weights alongside Experience and Education/Certification matching.
- **Centralized Prompt & Payload Optimization (`optimized_prompts.py`, M3 Agents)**: Created compact, zero-hallucination prompt builders for all 6 AI workflows and stripped repetitive prose/boilerplate from Interview Prep, Skill Gap, Customizer, Matching Reasoning, and Career Assistant replies.
