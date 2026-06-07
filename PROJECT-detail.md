# PROJECT-detail.md — global-scholarship-scout

## Executive Summary
**global-scholarship-scout** is an autonomous AI agent that discovers, normalizes, and intelligently ranks scholarship opportunities for students and researchers at all academic levels (bachelor, master, PhD, postdoc). It crawls authoritative sources — official scholarship portals, government grant programs, and the financial-aid pages of the world's top universities — on a recurring schedule using crawl4ai. A user-supplied LLM API key powers natural-language query understanding, smart eligibility checking, and personalized result ranking. No custom ML model is trained; the system is entirely built on crawling infrastructure, structured storage, and pluggable LLM APIs.

---

## Problem Statement

### The Fragmentation Problem
The global scholarship landscape is radically decentralized:
- Over 40,000 active scholarship programs exist worldwide at any given time (EducationUSA, 2023)
- Information is spread across 500+ distinct portals, government ministry websites, and university financial-aid pages
- 73% of eligible students fail to apply to scholarships they qualify for due to discovery friction (Sallie Mae, 2022)
- Deadlines vary from 2 weeks to 18 months before program start; missing them is irreversible
- Most aggregators (Fastweb, Scholarships.com) are US-centric and do not index international opportunities

### The Multi-Level, Multi-Domain Gap
- A student in Vietnam looking for a fully-funded master's in data science in Germany faces different sources than a medical researcher in Nigeria looking for a PhD fellowship in Japan
- Field-specific requirements (portfolio for arts, GRE for US programs, IELTS/TOEFL thresholds) are rarely captured in aggregated databases
- Government scholarship programs (Chevening, DAAD, Fulbright, MEXT, CSC, Erasmus+) each have their own portals with no unified discovery layer

### The Solution
An agent that:
1. Continuously crawls authoritative sources on a configurable schedule
2. Normalizes heterogeneous data into a unified scholarship schema
3. Accepts a user profile (academic level, field, nationality, GPA, language scores) and applies multi-dimensional filters
4. Uses the user's own LLM API key to understand natural-language queries, assess eligibility, and generate ranked results with explanations

---

## Target Users & Use Cases

| User Type | Use Case |
|---|---|
| Undergraduate student | Find fully-funded bachelor exchange programs in Europe for engineering majors |
| Master's applicant | Discover fully-funded CS master's in USA/UK/Germany with deadlines in the next 6 months |
| PhD candidate | Find PhD fellowships in bioinformatics with stipend ≥ $20,000/year |
| Postdoctoral researcher | Locate competitive international research fellowships in their niche field |
| Education counselor | Bulk-export scholarship lists for students by field and destination country |
| University advisor | Monitor new scholarship programs added each week across multiple domains |

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        USER INTERFACE LAYER                         │
│         CLI (rich/typer)  ·  FastAPI REST  ·  Streamlit Web UI      │
└────────────────────────────┬────────────────────────────────────────┘
                             │  user query + profile + API key
┌────────────────────────────▼────────────────────────────────────────┐
│                        LLM INTELLIGENCE LAYER                       │
│  Query Parser → Structured Filters                                  │
│  Eligibility Scorer (profile × scholarship requirements)            │
│  Result Ranker & Summarizer                                         │
│  Provider: Claude / GPT-4o / Gemini / Ollama (user-supplied key)   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────────┐
│                         SEARCH ENGINE LAYER                         │
│  SQLite FTS5 (keyword + structured filter)                          │
│  ChromaDB + all-MiniLM-L6-v2 (semantic, optional Phase 2)          │
│  Multi-filter: level · field · country · deadline · funding_type   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────────┐
│                           STORAGE LAYER                             │
│  SQLite: scholarships, sources, crawl_log, user_profiles           │
│  ChromaDB: embedding vectors (optional)                             │
│  File store: raw crawled HTML/JSON cache                            │
└────────────────────────────┬────────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────────┐
│                        NORMALIZE / PARSE LAYER                      │
│  Field extractor (deadline, funding_amount, level, field, country) │
│  Language tagger · GPA/IELTS threshold extractor                   │
│  JSON schema validator · Dirty data quarantine                      │
│  Deduplication (URL + content hash)                                 │
└────────────────────────────┬────────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────────┐
│                          CRAWLER LAYER                              │
│  crawl4ai async batch crawler                                       │
│  Targets: scholarship portals · gov programs · university pages    │
│  robots.txt compliance · rate limiting · retry logic               │
│  Scheduled via APScheduler (daily/weekly per source)               │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Tech Stack

| Component | Technology | Source |
|---|---|---|
| Web crawler | crawl4ai 0.4+ | https://github.com/unclecode/crawl4ai |
| HTTP client | httpx + playwright (via crawl4ai) | PyPI |
| Data storage | SQLite 3.45+ with FTS5 | stdlib |
| Semantic search | ChromaDB 0.5+ | https://github.com/chroma-core/chroma |
| Embeddings | sentence-transformers 3.x + all-MiniLM-L6-v2 | PyPI + HuggingFace |
| LLM client | anthropic 0.28+, openai 1.x, google-generativeai | PyPI |
| Local LLM fallback | ollama Python client | PyPI |
| Task scheduling | APScheduler 3.10+ | PyPI |
| CLI | typer + rich | PyPI |
| Web UI (optional) | Streamlit 1.35+ | PyPI |
| REST API (optional) | FastAPI 0.111+ + uvicorn | PyPI |
| Config management | python-dotenv + pydantic-settings | PyPI |
| Date parsing | dateparser 1.2+ | PyPI |
| HTML parsing | BeautifulSoup4 + lxml | PyPI |
| Data validation | pydantic 2.x | PyPI |
| Testing | pytest + pytest-asyncio | PyPI |
| Packaging | uv (fast Python package manager) | https://github.com/astral-sh/uv |

---

## ML/DL Models

No custom model training is required for this project.

| Model ID | Type | Purpose | Source |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | Sentence embedding | Semantic similarity search across scholarship descriptions | HuggingFace |
| `ml6team/keyphrase-extraction-kbir-inspec` | Token classification | Extract keyphrases from scholarship pages to aid indexing | HuggingFace |

Both are loaded via `transformers` / `sentence-transformers` inference only. No fine-tuning planned.

---

## Crawl Targets — Primary Sources

### Tier 1 — Major Global Portals
| Source | URL Pattern | Crawl Frequency |
|---|---|---|
| Scholarship Portal (StudyPortals) | studyportals.com/scholarships | Weekly |
| Opportunity Desk | opportunitydesk.org | Daily |
| Scholars4Dev | scholars4dev.com | Weekly |
| DAAD (Germany) | daad.de/en/find-funding | Weekly |
| Chevening (UK) | chevening.org | Monthly |
| Fulbright (US) | fulbrightprogram.org | Monthly |
| MEXT (Japan) | studyinjapan.go.jp | Monthly |
| CSC (China) | campuschina.org | Monthly |
| Erasmus+ | erasmus-plus.ec.europa.eu | Monthly |
| Commonwealth Scholarships | cscuk.fcdo.gov.uk | Monthly |
| ADB Scholarships | adb.org/work-with-us/careers/adb-scholarship-program | Monthly |
| AAUW Fellowships | aauw.org/resources/programs/fellowships-grants | Monthly |

### Tier 2 — Top University Financial Aid Pages
Crawl financial aid / scholarship pages of QS World Top 100 universities:
- MIT, Harvard, Stanford, Oxford, Cambridge, ETH Zurich, NUS, NTU, KAIST, and 90 others
- Target: `/financial-aid`, `/scholarships`, `/graduate/funding` URL patterns

### Tier 3 — Country-Specific Programs
| Region | Source |
|---|---|
| Southeast Asia | ASEAN scholarships, SEAMEO programs |
| Korea | GKS (Global Korea Scholarship) |
| Australia | Australia Awards |
| New Zealand | NZAID scholarships |
| Taiwan | Taiwan Scholarship Program |
| Turkey | Türkiye Scholarships |

---

## Unified Scholarship JSON Schema

```json
{
  "id": "sha256-hash-of-url",
  "title": "string",
  "provider": "string (organization name)",
  "source_url": "string (canonical URL)",
  "source_domain": "string",
  "levels": ["bachelor", "master", "phd", "postdoc", "short_course"],
  "fields": ["computer_science", "engineering", "medicine", ...],
  "countries_of_study": ["DE", "US", "JP", ...],
  "countries_of_origin": ["*"] or ["VN", "NG", ...],
  "funding_type": "full | partial | tuition_only | stipend_only | travel",
  "funding_amount_usd": 0,
  "deadline": "ISO-8601 date or null",
  "deadline_recurring": "annual | biannual | null",
  "language_requirements": {"IELTS": 6.5, "TOEFL": 90},
  "gpa_requirement": 3.0,
  "description": "string",
  "eligibility_summary": "string",
  "application_url": "string",
  "tags": ["STEM", "women-only", "developing-countries", ...],
  "crawled_at": "ISO-8601 datetime",
  "content_hash": "sha256",
  "status": "active | expired | unverified"
}
```

---

## External LLM API Integration

```
User provides API key in .env or via CLI prompt at startup.
The system never stores keys in the database or logs.

LLM tasks:
  1. Query parsing: "find fully funded CS PhDs in Europe" →
     {level: "phd", field: "computer_science", region: "EU", funding_type: "full"}

  2. Eligibility check: given user profile + scholarship requirements →
     {eligible: true/false, missing: ["IELTS >= 7.0"], tips: "..."}

  3. Result ranking: re-rank top-20 SQLite/ChromaDB results by fit score →
     sorted list with per-result explanation

  4. Summary generation: 3-sentence plain-language description of each top result

Provider priority chain:
  claude-opus-4-8 → claude-sonnet-4-6 (if claude)
  gpt-4o → gpt-4o-mini (if openai)
  gemini-1.5-pro → gemini-1.5-flash (if gemini)
  llama3.2:3b (if ollama, local fallback)
```

---

## Feature Specification

### MVP Features
- [ ] crawl4ai pipeline for Tier 1 sources (12 major portals)
- [ ] Unified schema normalization with deadline parsing and field tagging
- [ ] SQLite + FTS5 storage with content-hash deduplication
- [ ] Multi-filter search: level, field, country_of_study, deadline_window, funding_type
- [ ] User profile CRUD (level, field, nationality, GPA, IELTS/TOEFL scores)
- [ ] LLM-powered natural-language query → structured filter conversion
- [ ] LLM-powered eligibility checker per scholarship
- [ ] LLM-powered result ranker and summary generator
- [ ] CLI interface with formatted rich table output
- [ ] Export results to CSV / JSON
- [ ] Manual re-crawl trigger per source

### Advanced Features
- [ ] Semantic search via ChromaDB + all-MiniLM-L6-v2 embeddings
- [ ] Tier 2 university financial-aid page crawling (QS Top 100)
- [ ] Deadline alert system (email notification via SMTP)
- [ ] Saved search profiles with weekly digest
- [ ] Scholarship match score (0–100) displayed per result
- [ ] "Why am I eligible/ineligible?" explanation per scholarship
- [ ] Application checklist auto-generation (tailored to scholarship requirements)
- [ ] Streamlit web UI with visual filter panel
- [ ] FastAPI REST endpoints for integration with other agents (e.g., Folder 9's scholar agent)
- [ ] Admin dashboard: crawl health, schema validation error rate, new scholarships per week
- [ ] Country-of-origin filter for diaspora/underrepresented populations
- [ ] Multi-language UI (EN + VI as MVP languages)

---

## Full End-to-End Data Flow

1. **Scheduler triggers** crawl job for a configured source (e.g., daad.de)
2. **crawl4ai** fetches target pages asynchronously, renders JavaScript if needed
3. **HTML parser** extracts raw scholarship fields (title, deadline text, description, funding info)
4. **Normalizer** maps raw fields → unified JSON schema; dateparser converts deadline strings to ISO-8601
5. **Content hash** computed; duplicate entries (same URL, unchanged content) are skipped
6. **Field tagger** assigns `levels[]` and `fields[]` using keyword rules + keyphrase extraction model
7. **Validator** (pydantic) checks schema compliance; invalid records go to quarantine table
8. **SQLite** inserts/updates scholarship records; FTS5 index rebuilt incrementally
9. **ChromaDB** (optional) upserts embedding vector for semantic search
10. **User submits query** (CLI or web) with optional natural-language description
11. **LLM query parser** converts natural language to structured filter dict
12. **Search engine** applies filters → retrieves top-N candidates from SQLite/ChromaDB
13. **LLM eligibility scorer** evaluates each candidate against the user's stored profile
14. **LLM ranker** reorders top results by composite fit score
15. **LLM summarizer** generates 3-sentence plain-language description per top result
16. **Interface layer** renders ranked results in rich table (CLI) or card layout (web UI)
17. **User optionally saves** a result to their saved list or exports the full set

---

## Privacy & Security

| Concern | Mitigation |
|---|---|
| LLM API key exposure | Key loaded from `.env` only at runtime; never written to DB, logs, or serialized objects |
| User profile sensitivity | Profile stored in local SQLite (AES-256 encryption via SQLCipher optional flag) |
| Web crawling ethics | robots.txt respected; configurable rate limits (default 1 req/2s per domain); no login credential storage |
| Scholarship data accuracy | Source URL preserved; `crawled_at` timestamp visible; user warned when data is >30 days old |
| No PII in telemetry | No analytics, no phone-home behavior; fully offline-capable except LLM API calls |

---

## Key Python Dependencies

```
crawl4ai>=0.4.0
httpx>=0.27.0
playwright>=1.44.0
beautifulsoup4>=4.12.3
lxml>=5.2.0
dateparser>=1.2.0
pydantic>=2.7.0
pydantic-settings>=2.3.0
python-dotenv>=1.0.1
chromadb>=0.5.0
sentence-transformers>=3.0.0
transformers>=4.41.0
anthropic>=0.28.0
openai>=1.30.0
google-generativeai>=0.7.0
ollama>=0.2.0
apscheduler>=3.10.4
typer>=0.12.3
rich>=13.7.1
streamlit>=1.35.0
fastapi>=0.111.0
uvicorn>=0.30.0
pytest>=8.2.0
pytest-asyncio>=0.23.7
```

---

## Improvement Suggestions (Beyond Original Idea)

1. **Deadline countdown alerts** — push notifications (email/Telegram) when a saved scholarship deadline is 30, 14, and 7 days away
2. **Application document tracker** — checklist and document upload system per scholarship application (SOP, transcripts, references)
3. **Scholarship success rate data** — crawl forums (Reddit r/gradadmissions, TheGradCafe) to estimate acceptance rates and add to ranking signal
4. **Multi-language query support** — accept queries in Vietnamese, Chinese, Arabic (translate to EN before LLM processing)
5. **Browser extension companion** — when user visits a scholarship page, auto-check eligibility against their stored profile
6. **Integration with Folder 3 (omni-second-brain)** — import user's academic history from their knowledge graph to auto-fill profile
7. **Scholarship gap analysis** — identify which fields/levels have the fewest scholarships for the user's profile and suggest profile strengthening actions
8. **Historical deadline tracking** — predict next-year deadline for annual scholarships based on multi-year crawl history
9. **Peer comparison (anonymous)** — aggregate anonymized profile data to show "among users with your profile, X% received offers from this scholarship"
10. **PDF/DOCX application export** — generate a formatted cover letter / motivation letter draft tailored to a specific scholarship using the user's profile and LLM
