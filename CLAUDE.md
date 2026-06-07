# CLAUDE.md — global-scholarship-scout

## Project Identity
- **Name**: global-scholarship-scout
- **Tagline**: AI-powered scholarship discovery engine — multi-level, multi-domain, globally crawled
- **Folder**: `D:\Dungchan\15\`
- **Current Status**: Phase 0 — Planning & Research
- **Last Updated**: 2026-06-03

---

## Problem Being Solved
Finding relevant scholarships is a fragmented, time-consuming task. Information is scattered across hundreds of official portals, government websites, and university financial-aid pages — each with different formats, eligibility criteria, and deadline cycles. Students and researchers at the bachelor, master, and PhD levels spend dozens of hours manually sifting through irrelevant results. This agent automates the entire discovery pipeline: crawling authoritative sources on a recurring schedule, normalizing heterogeneous data into a unified schema, and using LLM intelligence (powered by the user's own API key) to rank, filter, and explain the best-fit opportunities for each individual user profile.

---

## Architecture Summary
```
[Crawl Layer]  crawl4ai → official scholarship portals + university sites + gov pages
     ↓
[Normalize]    deadline parser, field tagger, level classifier, JSON schema
     ↓
[Storage]      SQLite (structured) + ChromaDB (semantic embeddings, optional)
     ↓
[Search]       keyword + filter query engine + semantic search
     ↓
[LLM Layer]    user-supplied API key → query understanding, ranking, eligibility check
     ↓
[Interface]    CLI + optional FastAPI/Streamlit web UI
```

- **Platform**: Python 3.11+, runs locally or on a small VPS
- **ML Stack**: No custom ML model training. Optionally uses a local embedding model for semantic search.
- **Local SLM**: Not required; optional Ollama fallback if user has no API key
- **External LLMs**: Pluggable via user-supplied key (Claude, GPT-4o, Gemini) — required for best results

---

## Key Technical Decisions
1. **No custom ML training** — the idea explicitly states no ML model building; leverage pretrained embeddings and LLM APIs only
2. **User-owned API keys** — the agent never stores or proxies API keys; keys are injected at runtime via env var or config file
3. **crawl4ai as the primary crawler** — handles JavaScript-heavy scholarship portals, respects robots.txt, supports async batch crawling
4. **Unified scholarship schema** — all crawled data is normalized to a fixed JSON schema before storage; dirty data is quarantined, not dropped
5. **Pluggable LLM backend** — supports Claude API, OpenAI GPT-4o, Google Gemini, and local Ollama (graceful fallback chain)
6. **SQLite + FTS5** — full-text search built into SQLite removes dependency on external search infrastructure for MVP
7. **Semantic search optional** — ChromaDB + `sentence-transformers/all-MiniLM-L6-v2` added in Phase 2 for fuzzy/intent-based queries
8. **Incremental crawling** — each run stores a content hash; only changed/new pages trigger re-processing

---

## External LLM API Integrations

| Provider | Purpose | Config Key | Notes |
|---|---|---|---|
| Anthropic Claude | Query understanding, ranking, eligibility explanation | `ANTHROPIC_API_KEY` | User-supplied |
| OpenAI GPT-4o | Same as above (alternative) | `OPENAI_API_KEY` | User-supplied |
| Google Gemini | Same as above (alternative) | `GOOGLE_API_KEY` | User-supplied |
| Local Ollama | Fallback when no cloud key provided | `OLLAMA_BASE_URL` | No key required |

Provider selection: `LLM_PROVIDER=claude|openai|gemini|ollama` in `.env`

---

## HuggingFace Models in Use

| Model ID | Purpose | Link |
|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Local semantic embedding for scholarship similarity search | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 |
| `ml6team/keyphrase-extraction-kbir-inspec` | Keyword/keyphrase extraction from scholarship descriptions | https://huggingface.co/ml6team/keyphrase-extraction-kbir-inspec |

Both models are inference-only (no fine-tuning). Used optionally in Phase 2.

---

## Current Active Development Tasks
- [ ] Define unified scholarship JSON schema (level, field, country, deadline, funding_type, eligibility, url, source)
- [ ] Identify and prioritize top 30 crawl targets (portals + university pages)
- [ ] Set up crawl4ai async pipeline with content-hash deduplication
- [ ] Implement SQLite schema + FTS5 indexing
- [ ] Build filter query engine (level, field, country, deadline window, funding type)
- [ ] Implement LLM provider abstraction layer (Claude/OpenAI/Gemini/Ollama)
- [ ] Build user profile schema (current level, field, nationality, GPA, language proficiency)
- [ ] LLM-powered eligibility scorer and ranker
- [ ] CLI interface with rich output
- [ ] Scheduled re-crawl cron job

---

## Related Files
- `PROJECT-detail.md` — full technical specification and data sources
- `PROJECT-DEVELOPMENT-PHASE-TRACKING.md` — phase-by-phase roadmap with milestones
- `SECOND-KNOWLEDGE-BRAIN.md` — knowledge base: research, tools, crawl4ai config, self-update protocol
