# InternAI Springboard — Internship Dataset & Knowledge Base Documentation

**Source Corpus:** [`data/jobs/internships_curated.json`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/data/jobs/internships_curated.json) (`175` validated postings)  
**Vector Store:** Persistent ChromaDB HNSW Index at `data/vectorstore` (`700` indexed chunks)

---

## 1. Exact Curated Dataset Statistics

All statistics below were computed directly against `data/jobs/internships_curated.json` (`175` total postings):

### 1.1 Overall Corpus Metrics
| Metric | Measured Value |
| :--- | ---: |
| **Total Curated Internship Postings** | **`175`** |
| **Engineering Domains Covered** | **`7`** |
| **Total Section-Aware Indexed Chunks** | **`700`** (`4` sections per posting) |
| **Average Required Skills / Posting** | **`4.0`** |
| **Average Preferred Skills / Posting** | **`4.0`** |
| **Mean Description Length** | **`246.69 chars`** |

### 1.2 Domain / Category Distribution
| # | Engineering Domain | Count | Share (%) |
| :-: | :--- | ---: | ---: |
| 1 | `AI / Machine Learning & GenAI` | `40` | `22.86%` |
| 2 | `Backend & Distributed Systems` | `40` | `22.86%` |
| 3 | `Full-Stack Web & Applications` | `32` | `18.29%` |
| 4 | `Data Engineering & Analytics` | `21` | `12.00%` |
| 5 | `Cloud, DevOps, Platform & SRE` | `18` | `10.29%` |
| 6 | `Mobile & Systems Software` | `12` | `6.86%` |
| 7 | `Cybersecurity, Tooling & Quality Engineering` | `12` | `6.86%` |
| — | **Total** | **`175`** | **`100.00%`** |

### 1.3 Work Mode & Remote Availability Breakdown
| Work Mode (`work_mode`) | Postings | Share (%) | `is_remote` Flag | Count |
| :--- | ---: | ---: | :--- | ---: |
| `Hybrid` | `108` | `61.71%` | `False` (Hybrid + On-site) | `140` (`80.00%`) |
| `Remote` | `35` | `20.00%` | `True` (Fully Remote) | `35` (`20.00%`) |
| `On-site` | `32` | `18.29%` | — | — |

### 1.4 Top 10 Geographic Locations
| Rank | Location | Postings | Rank | Location | Postings |
| :-: | :--- | ---: | :-: | :--- | ---: |
| 1 | `Bengaluru, India` | `58` | 6 | `London, UK` | `8` |
| 2 | `San Francisco, CA` | `19` | 7 | `Pune, India` | `8` |
| 3 | `Hyderabad, India` | `16` | 8 | `New York, NY` | `8` |
| 4 | `Remote (Global)` | `12` | 9 | `Austin, TX` | `7` |
| 5 | `Remote (US)` | `12` | 10 | `Seattle, WA` | `4` |

*(Remaining `23` postings cover additional engineering hubs and regional remote locations; compensation spans regional formats such as `₹80,000–₹85,000 / month`, `£3,800 / month`, and `$52 / hour`.)*

---

## 2. Data Curation Methodology & Posting Schema

Each record is validated at load time by [`DatasetLoaderService`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/dataset_loader.py) using Pydantic v2 [`StandardJobPosting`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/schemas/job.py) (`model_validate`) with automatic whitespace normalization (`normalize_list_strings` and `normalize_text_bullets`).

| Schema Field | Type | Purpose in Retrieval & Agent Pipelines |
| :--- | :--- | :--- |
| `id` | `str` | Canonical stable key (`job_001` .. `job_175`) across RAG, Agents & Tracker |
| `job_title`, `company` | `str` | Primary identifiers cited across UI cards, Customizer, and Chat grounding |
| `location`, `work_mode`, `is_remote` | `str`, `bool` | Pre-RRF metadata filtering & comparison display |
| `job_description` | `str` | Role overview indexed in `#overview` chunk and CrossEncoder snippet |
| `responsibilities` | `List[str]` | Operational duties used in `#responsibilities` chunk, Skill Gap & Interview Prep |
| `required_skills` | `List[str]` | Mandatory requirements weighted `40%` in Matching (`FACET_WEIGHTS`) |
| `preferred_skills` | `List[str]` | Bonus skills weighted `8%` in Matching (`FACET_WEIGHTS`) |
| `qualifications`, `experience_requirements`, `education_requirements` | `List[str] / str` | Qualification checks in `_compute_education_score` & `Qualification Gaps` |
| `stipend`, `domain`, `tags`, `posted_at` | `Optional[str] / List[str]` | Compensation transparency, domain filtering, and topic tagging |

---

## 3. Data Preprocessing & Canonical Skill Normalization

To ensure resume terminology variations never cause false-negative matches or contradictions across agents, [`matching_agent.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/matching_agent.py) defines:
1. **Symbol-Preserving Token Normalization (`_normalize_token`)**: Retains language symbols (`+`, `#`, `.`, `/`, `-`) so `C++`, `C#`, `Next.js`, `Node.js`, `CI/CD`, and `HTML5/CSS3` remain distinct tokens instead of collapsing to generic strings.
2. **Bidirectional Alias Normalization (`SYNONYM_MAP` + `ALIAS_TO_SYNONYMS`)**: Maps each alias symmetrically to its canonical synonym bucket—shared identically by `JobResumeMatchingAgent._match_skill` and `SkillGapAgent._match_skill`:
   - `kubernetes` ↔ `k8s`
   - `postgresql` ↔ `postgres`, `psql`
   - `javascript` ↔ `js`, `ecmascript`
   - `typescript` ↔ `ts`
   - `machine learning` ↔ `ml`
   - `deep learning` ↔ `dl`
   - `generative ai` / `llms` ↔ `genai`, `gen ai`, `llm`, `large language models`
   - `react` ↔ `react.js`, `reactjs` | `next.js` ↔ `nextjs`, `next` | `node.js` ↔ `nodejs`, `node`
   - `ci/cd` ↔ `cicd`, `continuous integration`, `github actions`, `gitlab ci`
   - `fastapi` ↔ `fast-api`, `fast api` | `tailwind css` ↔ `tailwind`, `tailwindcss`
   - `rag` ↔ `retrieval-augmented generation`, `retrieval augmented generation`

---

## 4. Section-Aware Chunking Strategy (`ChunkingService`)

Defined in [`backend/app/services/chunking_service.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/chunking_service.py):
- **Configuration (`get_chunking_config()`)**:
  - `strategy`: `"section_aware"`
  - `DEFAULT_CHUNK_SIZE`: `512` tokens
  - `DEFAULT_CHUNK_OVERLAP`: `64` tokens
  - `sections_per_job`: `4` (`700` total chunks across `175` postings)
- **Four Semantic Sections per Posting**:
  1. `{job.id}#overview`: Title, Company, Domain, Location, Remote flag, and word-boundary clamped description (`_bound_section_text`, `max_chars=1600, overlap_chars=160`).
  2. `{job.id}#responsibilities`: Role/company context + key engineering duties.
  3. `{job.id}#required_skills`: Required skills, minimum qualifications, and experience tier.
  4. `{job.id}#preferred_skills`: Preferred stack, education requirements, and domain tags.
- **Metadata Attached to Every Chunk**: `job_id`, `chunk_id`, `chunk_type`, `job_title`, `company`, `domain`, `location`, `work_mode`, `is_remote`, `required_skills`, `stipend`.

---

## 5. Embedding Model & Precomputation Optimization (`LocalEmbeddingService`)

Defined in [`backend/app/services/embedding_service.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/embedding_service.py):
- **Primary Dense Encoder**: `BAAI/bge-small-en-v1.5` (`384`-dimensional L2-normalized vectors via `SentenceTransformer(..., normalize_embeddings=True)`), with deterministic local fallback (`all-MiniLM-L6-v2` / SHA-256 hashed projection) if weights are unavailable.
- **ChromaDB Index Parameters (`HNSW_INDEX_CONFIG`)**:
  - `hnsw:space = "cosine"`
  - `hnsw:construction_ef = 128`
  - `hnsw:search_ef = 64`
  - `hnsw:M = 16`
- **Performance Optimizations (M4.3)**:
  1. **Batch-Precomputed Job Matrix (`_ensure_all_job_embeddings`)**: All `175` job vectors are encoded in batches (`batch_size=64`) once per `JobResumeMatchingAgent` singleton and stored L2-normalized (`_job_emb_vectors`), making candidate cosine similarity a single vectorized `np.dot` operation.
  2. **Bounded Query Embedding LRU Cache (`_embedding_cache`)**: `OrderedDict` caching up to `512` normalized query embeddings.
  3. **Chroma Collection Handle Cache (`_collection_cache`)**: Reuses persistent ChromaDB collection references across queries.
  4. **NumPy Cosine Similarity**: Replaces Python scalar loops with `np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))`.

---

## 6. Hybrid Indexing & Retrieval Pipeline (`HybridRetrievalService`)

Defined in [`backend/app/services/retrieval_service.py`](file:///c:/Users/Daksh/Desktop/M1InfosysSpringboard/backend/app/services/retrieval_service.py):

1. **Dual-Channel Candidate Generation**:
   - **Dense Channel (`_dense_search`)**: Queries ChromaDB `"internship_chunks"` (`top_n = 45` for `top_k <= 10`, else `60`), converting cosine distance to similarity `max(0.0, 1.0 - float(dist))`.
   - **Sparse Channel (`BM25Retriever`)**: Symbol-preserving tokenizer (`k1 = 1.5, b = 0.75`) querying **precomputed inverted term postings** (`self.postings`) over the `700` chunks (`top_n = 45` for `top_k <= 10`, else `60`).
2. **Weighted Reciprocal Rank Fusion (`_reciprocal_rank_fusion`)**:
   - Merges chunk ranks across channels with **`DENSE_WEIGHT = 0.55`**, **`SPARSE_WEIGHT = 0.45`**, and **`RRF_K = 60`**, aggregating chunk scores at the `job_id` level after `domain` / `is_remote` filtering.
3. **Focused Cross-Encoder Re-Ranking (`_cross_encoder_rerank`)**:
   - Selects top `rerank_pool = min(12, max(top_k + 4, 8))` fused candidates (for `top_k <= 10`, else `min(25, top_k + 5)`) and scores `(query, concise_job_text)` (`Title`, `Company`, `Domain`, `Required Skills`, and first `260` description chars) using `cross-encoder/ms-marco-MiniLM-L-6-v2` (`batch_size=32`).
4. **Sigmoid Calibration & Out-of-Domain Suppression**:
   - Maps logits to `[0, 1]` via `ce_prob = 1 / (1 + exp(-s))`.
   - **Noise Suppression Gate**: If `ce_prob < 0.05`, the score remains unblended near `0.0` (suppressing out-of-domain queries such as `"marine biologist"` or `"french pastry chef"` to `0.0`). Otherwise blends `0.85 * ce_prob + 0.15 * norm_rrf` (`0.7612` mean in-domain top score).
5. **Bounded Retrieval LRU Cache (`_result_cache`)**:
   - Caches up to `256` normalized `(query, domain, is_remote, top_k, use_reranker)` responses, delivering `0.06 ms` warm lookup latency (`99.99%` speedup).
