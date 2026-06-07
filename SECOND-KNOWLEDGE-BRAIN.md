# SECOND-KNOWLEDGE-BRAIN.md — global-scholarship-scout

> Self-improving knowledge base. Updated automatically via crawl4ai pipeline (weekly). Manual additions date-stamped. Covers: web crawling, information extraction, scholarship systems, search engines, LLM-powered retrieval.

---

## Core Concepts & Theoretical Foundations

### Information Retrieval (IR)
- **TF-IDF**: Term Frequency × Inverse Document Frequency — foundational relevance scoring for keyword search. Still effective for short scholarship descriptions.
- **BM25**: Probabilistic extension of TF-IDF used in Elasticsearch and SQLite FTS5 (via `bm25()` auxiliary function). Better than TF-IDF for short queries against variable-length documents.
- **Semantic Search / Dense Retrieval**: Encode query and documents into dense vector space; retrieve by cosine similarity. Bi-encoder models (e.g., all-MiniLM-L6-v2) are the standard for first-stage retrieval.
- **Hybrid Search**: Combine keyword (BM25) and semantic (dense) search scores via reciprocal rank fusion (RRF) or linear interpolation. Outperforms either alone on heterogeneous corpora.
- **Faceted Search**: Structured filtering on categorical/numerical attributes applied as post-filter or pre-filter to candidate sets. Standard in e-commerce; directly applicable to scholarship search (level, field, country, deadline).

### Web Crawling & Extraction
- **robots.txt**: Standard protocol for crawl permission. Always respect `Disallow` rules. `crawl4ai` handles this automatically when configured.
- **Crawl politeness**: Rate limiting (delays between requests), identifying via `User-Agent`, avoiding peak server hours. Industry norm: 1–2 seconds between requests per domain.
- **JavaScript rendering**: Many modern scholarship portals (studyportals.com, opportunitydesk.org) use client-side rendering. Requires headless browser (Playwright/Puppeteer) to execute JS before extracting content. `crawl4ai` bundles this.
- **Content hash deduplication**: Hash the normalized content (not the raw HTML); skip re-processing if unchanged. Critical for efficient incremental crawling.
- **Sitemap.xml**: Many university sites expose scholarship pages via `sitemap.xml`. Parsing sitemaps is faster than recursive link-following.
- **Structured data extraction**: Many modern pages embed `application/ld+json` (schema.org markup) — prefer this over fragile CSS selectors when available.

### LLM-Powered Information Extraction
- **Function calling / JSON mode**: Instruct LLMs to return structured JSON rather than prose. Critical for reliable query parsing and eligibility assessment. Claude and GPT-4o support this natively.
- **RAG (Retrieval-Augmented Generation)**: Retrieve relevant scholarship records first, then pass them as context to the LLM for ranking/explanation. Prevents hallucination of scholarship details.
- **Prompt caching**: Anthropic Claude supports prompt caching — cache the system prompt and scholarship database summary to reduce cost on repeated queries.
- **Chain-of-thought eligibility check**: Ask the LLM to reason step-by-step through each eligibility criterion before giving a final verdict. Improves accuracy over direct answer prompting.

### Recommendation Systems (Applied to Scholarship Matching)
- **Content-based filtering**: Match scholarship attributes to user profile attributes. Interpretable, no cold-start problem, works with sparse data.
- **Collaborative filtering**: "Users with your profile found these scholarships useful." Requires user interaction data — Phase 5+ enhancement only.
- **Profile-based ranking**: Compute a weighted match score across multiple dimensions (level match, field match, GPA threshold, language threshold, funding type preference). Simple, effective, explainable.

---

## Key Research Papers

| Title | Authors | Year | Venue | Link | Relevance |
|---|---|---|---|---|---|
| Efficient Estimation of Word Representations in Vector Space (Word2Vec) | Mikolov et al. | 2013 | arXiv | https://arxiv.org/abs/1301.3781 | Foundation for dense text embeddings used in semantic search |
| BERT: Pre-training of Deep Bidirectional Transformers | Devlin et al. | 2018 | arXiv | https://arxiv.org/abs/1810.04805 | Backbone of sentence embedding models (all-MiniLM, etc.) |
| Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks | Reimers & Gurevych | 2019 | EMNLP | https://arxiv.org/abs/1908.10084 | Direct basis for all-MiniLM-L6-v2; defines the bi-encoder paradigm |
| Dense Passage Retrieval for Open-Domain Question Answering | Karpukhin et al. | 2020 | arXiv | https://arxiv.org/abs/2004.04906 | Canonical paper for dense retrieval; informs ChromaDB integration |
| Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks | Lewis et al. | 2020 | NeurIPS | https://arxiv.org/abs/2005.11401 | Foundation of RAG pattern used in LLM re-ranking |
| Precise Zero-Shot Dense Retrieval without Relevance Labels (HyDE) | Gao et al. | 2022 | arXiv | https://arxiv.org/abs/2212.10496 | HyDE: generate hypothetical document for query expansion; improves semantic search quality |
| Large Language Models are Zero-Shot Rankers for Recommendation | Hou et al. | 2023 | arXiv | https://arxiv.org/abs/2305.08845 | LLM as a re-ranker — directly applicable to Phase 3 LLM result ranking |
| Crawl4AI: Open-source LLM-friendly Web Crawler & Scraper | Hassani | 2024 | GitHub | https://github.com/unclecode/crawl4ai | Primary crawling framework; handles JS rendering, structured extraction |
| FTS5: Full-Text Search Engine for SQLite | Hipp | 2015 | SQLite docs | https://www.sqlite.org/fts5.html | BM25-based full-text search built into SQLite — FTS5 engine reference |
| Reciprocal Rank Fusion outperforms Condorcet and Individual Rank Learning Methods | Cormack et al. | 2009 | SIGIR | https://dl.acm.org/doi/10.1145/1571941.1572114 | RRF for combining keyword + semantic search scores |

---

## State-of-the-Art ML/DL Models

| Model ID | HuggingFace Link | Purpose | Notes |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 | Fast, lightweight sentence embeddings for semantic search | 22M params, 384-dim, 14,200 sentences/sec on CPU; ideal for local deployment |
| `sentence-transformers/all-mpnet-base-v2` | https://huggingface.co/sentence-transformers/all-mpnet-base-v2 | Higher-quality embeddings (slower) | 109M params; use when quality > speed |
| `BAAI/bge-m3` | https://huggingface.co/BAAI/bge-m3 | Multilingual embeddings (EN+VI+100 more) | Useful for multilingual scholarship query support |
| `ml6team/keyphrase-extraction-kbir-inspec` | https://huggingface.co/ml6team/keyphrase-extraction-kbir-inspec | Keyphrase extraction from scholarship descriptions | Used for tag generation and FTS5 index enrichment |
| `dslim/bert-base-NER` | https://huggingface.co/dslim/bert-base-NER | Named Entity Recognition | Extracts organization names, locations from scholarship text |

---

## Tools, Libraries & Frameworks

| Tool | GitHub / Docs | Use Case |
|---|---|---|
| crawl4ai | https://github.com/unclecode/crawl4ai | Async LLM-friendly web crawler with JS rendering |
| Playwright | https://playwright.dev/python | Headless browser; bundled in crawl4ai for JS-heavy pages |
| BeautifulSoup4 | https://www.crummy.com/software/BeautifulSoup | HTML parsing for static pages |
| dateparser | https://github.com/scrapinghub/dateparser | Parse heterogeneous date strings ("by November 30", "31 Oct 2025") into ISO-8601 |
| ChromaDB | https://github.com/chroma-core/chroma | Local vector database for semantic search; no server required |
| sentence-transformers | https://github.com/UKPLab/sentence-transformers | Load and run HuggingFace embedding models locally |
| Pydantic v2 | https://github.com/pydantic/pydantic | Schema validation + serialization for scholarship JSON |
| APScheduler | https://github.com/agronholm/apscheduler | In-process job scheduler for recurring crawl jobs |
| Typer | https://github.com/tiangolo/typer | Build CLI with type hints; supports rich output integration |
| Rich | https://github.com/Textualize/rich | Beautiful terminal formatting (tables, progress bars, panels) |
| Streamlit | https://github.com/streamlit/streamlit | Rapid web UI for data apps; used for optional Phase 5 UI |
| FastAPI | https://github.com/fastapi/fastapi | High-performance REST API (optional Phase 5 integration layer) |
| python-dotenv | https://github.com/theskumar/python-dotenv | Load .env files for API key configuration |
| Ruff | https://github.com/astral-sh/ruff | Fast Python linter + formatter (replaces flake8 + black) |
| uv | https://github.com/astral-sh/uv | Fast Python package manager and virtual env tool |
| httpx | https://github.com/encode/httpx | Async HTTP client; used for direct API calls |

---

## Data Sources for Scholarship Discovery

### Tier 1 — Major International Portals
| Source | URL | Coverage | Notes |
|---|---|---|---|
| StudyPortals Scholarships | https://www.studyportals.com/scholarships | Global, all levels | Large database, JS-rendered |
| Opportunity Desk | https://opportunitydesk.org | Global, especially developing countries | Daily updates |
| Scholars4Dev | https://www.scholars4dev.com | Developing country focus | Well-structured HTML |
| DAAD | https://www.daad.de/en/find-funding | Germany-focused | Official German gov |
| Chevening | https://www.chevening.org | UK, global applicants | UK Foreign Office |
| Fulbright | https://fulbrightprogram.org | US-focused | US State Dept |
| MEXT | https://www.studyinjapan.go.jp | Japan | Japanese gov |
| CSC | https://www.campuschina.org | China | Chinese gov |
| Erasmus+ | https://erasmus-plus.ec.europa.eu | EU | European Commission |
| Commonwealth | https://cscuk.fcdo.gov.uk | Commonwealth nations | UK FCDO |
| ADB Scholarships | https://www.adb.org/work-with-us/careers/adb-scholarship-program | Asia/Pacific | Asian Dev Bank |
| AAUW | https://www.aauw.org/resources/programs/fellowships-grants | Women in STEM | US-based |

### Additional Sources (Phase 4)
| Source | URL | Notes |
|---|---|---|
| Australia Awards | https://www.australiaawards.gov.au | AusAid-backed |
| GKS Korea | https://www.studyinkorea.go.kr/en/sub/gks/allniv_invite.do | South Korean gov |
| Taiwan Scholarship | https://www.studyintaiwan.org/scholarship.html | MOE Taiwan |
| Türkiye Scholarships | https://www.turkiyeburslari.gov.tr | Turkish Presidency |
| SEAMEO | https://www.seameo.org | SE Asia regional |

---

## Self-Update Protocol

### crawl4ai Configuration for Knowledge Base Updates

```python
# src/knowledge/knowledge_updater.py
# Target sources and queries for SECOND-KNOWLEDGE-BRAIN.md auto-update

ARXIV_QUERIES = [
    "scholarship recommendation system LLM",
    "web crawling information extraction structured data",
    "academic grant discovery natural language processing",
    "LLM-powered search ranking retrieval augmented generation",
    "automated scholarship matching user profile"
]

ARXIV_CATEGORIES = [
    "cs.IR",   # Information Retrieval
    "cs.LG",   # Machine Learning
    "cs.AI",   # Artificial Intelligence
    "cs.CL",   # Computation and Language
]

HUGGINGFACE_PAPERS_QUERIES = [
    "text embedding retrieval",
    "semantic search dense retrieval",
    "LLM structured output extraction"
]

SOURCES = [
    {"url": "https://arxiv.org/search/?query={query}&searchtype=all&start=0",
     "type": "arxiv", "frequency": "weekly"},
    {"url": "https://huggingface.co/papers?q={query}",
     "type": "hf_papers", "frequency": "weekly"},
    {"url": "https://paperswithcode.com/search?q_meta=&q_type=&q={query}",
     "type": "pwc", "frequency": "weekly"},
]

UPDATE_FREQUENCY = "weekly"
MAX_NEW_PAPERS_PER_RUN = 10
DATE_FORMAT = "%Y-%m-%d"
```

### Update Procedure
1. APScheduler triggers `KnowledgeCrawler.run()` every Sunday at 02:00
2. crawl4ai fetches first page of results for each query × source combination
3. Parser extracts: title, authors, year, venue, abstract, URL
4. LLM (if API key configured) generates 1-sentence relevance note
5. New entries appended to **Key Research Papers** table in this file with date stamp
6. Duplicate check via URL — already-indexed papers are skipped
7. Log entry added to **Knowledge Update Log** section

---

## Knowledge Update Log

| Date | Source | Entries Added | Summary |
|---|---|---|---|
| 2026-06-03 | Manual (initial) | All sections | Initial knowledge base creation |

---

## Field Taxonomy Reference

Canonical field tags used in the unified scholarship schema:

```
STEM:
  computer_science, data_science, artificial_intelligence, cybersecurity,
  software_engineering, electrical_engineering, mechanical_engineering,
  civil_engineering, chemical_engineering, biomedical_engineering,
  mathematics, statistics, physics, chemistry, biology, biochemistry,
  environmental_science, materials_science, neuroscience, genomics

Medicine & Health:
  medicine, public_health, nursing, pharmacy, dentistry, veterinary,
  epidemiology, global_health

Social Sciences & Humanities:
  economics, political_science, sociology, psychology, anthropology,
  history, philosophy, linguistics, literature, cultural_studies,
  international_relations, peace_studies

Business & Law:
  business_administration, finance, accounting, management, marketing,
  entrepreneurship, law, international_law, human_rights

Arts & Design:
  fine_arts, graphic_design, architecture, film, music, performing_arts,
  journalism, communications, media_studies

Education:
  education, pedagogy, educational_technology, early_childhood

Agriculture & Environment:
  agriculture, food_science, forestry, marine_science, climate_change,
  sustainability, urban_planning

Cross-domain:
  gender_studies, development_studies, area_studies
```

---

## Scholarship Level Taxonomy

```
bachelor    → Undergraduate degree (3–4 year programs, exchange semesters)
master      → Master's degree (MSc, MA, MBA, LLM, MEng)
phd         → Doctoral degree (PhD, DPhil, Dr.rer.nat)
postdoc     → Post-doctoral fellowship / research position
short_course → Certificate, diploma, summer school, professional development (< 1 year)
```

---

## Funding Type Taxonomy

```
full         → Tuition + living stipend + travel (all expenses covered)
partial      → Some expenses covered (e.g., tuition only, or partial tuition)
tuition_only → Tuition waiver with no stipend
stipend_only → Monthly allowance with no tuition coverage
travel       → Travel grant only
```
